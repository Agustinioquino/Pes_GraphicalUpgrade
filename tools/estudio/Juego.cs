// Abrir el juego, decirle que cargar (Estudio.lua de Sider) y llevarlo solo por los menus hasta la escena (src/estudio.cpp).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;

static class Obra   // lo que se esta haciendo: para contarlo y para poder pararlo
{
    public static Action<string> Decir = Console.WriteLine; public static volatile bool Parar;
    static volatile int limpiando;   // mientras se devuelve lo tocado, PARAR no corta: primero se termina de devolver
    public static void Seguir() { if (Parar && limpiando == 0) throw new Aviso("Parado."); }
    public static void Limpiar(Action a) { limpiando++; try { a(); } finally { limpiando--; } }   // un solo hilo trabaja por vez
    public static void Dormir(int ms) { for (int t = 0; t < ms; t += 50) { Seguir(); Thread.Sleep(Math.Min(50, ms - t)); } }
}

class Ini   // "clave = valor"; ; y # comentan; una clave puede repetirse
{
    public readonly List<KeyValuePair<string, string>> Todo = new List<KeyValuePair<string, string>>();
    public Ini(string ruta) { foreach (var l in File.ReadAllLines(ruta, Encoding.UTF8)) { var s = l.Trim(); int i = s.IndexOf('='); if (i > 0 && s[0] != ';' && s[0] != '#') Agregar(s.Substring(0, i), s.Substring(i + 1)); } }
    public Ini() { }
    public void Agregar(string k, string v) { Todo.Add(new KeyValuePair<string, string>(k.Trim().ToLowerInvariant(), v.Trim())); }
    public string Uno(string k, string def = "") { var r = Todo.LastOrDefault(x => x.Key == k); return string.IsNullOrEmpty(r.Value) ? def : r.Value; }
    public IEnumerable<string> Varios(string k) { return Todo.Where(x => x.Key == k && x.Value != "").Select(x => x.Value); }
}

class Pedido   // que tiene que cargar el juego. Lo lee Estudio.lua; vence solo, asi nunca queda nada puesto si el Estudio se cierra
{
    public static readonly string[] Claves = { "estadio", "hora", "clima", "estacion", "archivo", "carpeta", "anotar", "flujo" };
    static readonly Dictionary<string, string[]> Valores = new Dictionary<string, string[]> {
        { "hora", new[] { "dia", "noche" } }, { "clima", new[] { "sol", "lluvia", "nieve" } }, { "estacion", new[] { "verano", "invierno" } } };
    public readonly Ini Datos = new Ini();
    public bool Vacio { get { return Datos.Todo.Count == 0; } }
    public bool PideEscena { get { return Datos.Uno("estadio") + Datos.Uno("hora") + Datos.Uno("clima") + Datos.Uno("estacion") != ""; } }

    static string Disco(string ruta, bool carpeta)   // una ruta del disco que el Lua de Sider pueda abrir
    {
        if (ruta.Any(c => c > 126 || c < 32)) throw new Aviso("La ruta no puede tener acentos ni letras raras (Sider no la abre): " + ruta);
        string r = Path.GetFullPath(ruta);
        if (carpeta ? !Directory.Exists(r) : !File.Exists(r) || new FileInfo(r).Length == 0) throw new Aviso((carpeta ? "No encuentro la carpeta " : "No encuentro el archivo ") + r);
        return r.TrimEnd('\\', '/');
    }
    public void Agregar(string k, string v)
    {
        k = k.Trim().ToLowerInvariant(); v = v.Trim(); if (v == "") return;
        if (Array.IndexOf(Claves, k) < 0) throw new Aviso("No se que es \"" + k + "\". Se puede pedir: " + string.Join(", ", Claves));
        string[] ok; int n;
        if (Valores.TryGetValue(k, out ok) && Array.IndexOf(ok, v.ToLowerInvariant()) < 0) throw new Aviso(k + " tiene que ser: " + string.Join(" o ", ok));
        if (k == "estadio" && v.ToLowerInvariant() == "local") return;   // (01/01) el del equipo local: lo elige el juego (o Stadium Server), no se fuerza nada
        if (k == "estadio" && (!int.TryParse(v, out n) || n < 1 || n > 999)) throw new Aviso("El estadio va por numero (1 a 999), o \"local\" = el del equipo local.");
        if (k == "archivo")
        {
            int i = v.IndexOf('>'); if (i < 1) throw new Aviso("Un archivo se pide asi: archivo = nombre o ruta en el juego > archivo del disco");
            string adentro = v.Substring(0, i).Trim().Replace('/', '\\').TrimStart('\\').ToLowerInvariant(), afuera = Disco(v.Substring(i + 1).Trim(), false);
            if (adentro == "" || adentro.IndexOf(':') >= 0 || adentro.Contains("..") || adentro.Any(c => c > 126 || c < 32)) throw new Aviso("La ruta del juego empieza en \"common\\...\" o es solo el nombre del archivo: " + adentro);
            if (Path.GetExtension(adentro) != Path.GetExtension(afuera).ToLowerInvariant()) throw new Aviso("Los dos archivos tienen que ser del mismo tipo: " + adentro + " y " + Path.GetFileName(afuera));
            if (Flujo.EsDeFlujo(adentro)) throw new Aviso("Los archivos de flujo de los menus no se cambian con \"archivo\" (quedarian puestos sin control): se piden con  flujo = Pantalla.evento > Pantalla nueva");
            v = adentro + " > " + afuera;
        }
        else if (k == "carpeta")
        {
            v = Disco(v, true);
            if (Directory.Exists(Path.Combine(v, "common\\script\\flow"))) throw new Aviso("Esa carpeta trae archivos de flujo de los menus (common\\script\\flow): no se entregan por carpeta, se piden con  flujo = Pantalla.evento > Pantalla nueva");
        }
        else if (k == "flujo") v = Flujo.Revisar(v);
        else v = v.ToLowerInvariant();
        if (v.IndexOf('\n') >= 0 || v.IndexOf('\r') >= 0) throw new Aviso("Valor de mas de un renglon.");
        Datos.Agregar(k, v);
    }
    public static Pedido De(Ini i) { var p = new Pedido(); foreach (var kv in i.Todo) if (Array.IndexOf(Claves, kv.Key) >= 0) p.Agregar(kv.Key, kv.Value); return p; }
    // "flujo" no va al pedido: el programa arma el archivo de flujo cambiado y lo pide como un "archivo" mas (extra)
    public string Texto(long vence, long serie, IEnumerable<string> extra = null)
    {
        return "vence = " + vence + "\r\nserie = " + serie + "\r\n" + string.Concat(Datos.Todo.Where(x => x.Key != "flujo").Select(x => x.Key + " = " + x.Value + "\r\n")) + string.Concat((extra ?? new string[0]).Select(x => x + "\r\n"));
    }
    public bool SoloFlujo { get { return Datos.Todo.All(x => x.Key == "flujo"); } }
    public override string ToString() { return Vacio ? "nada" : string.Join(", ", Datos.Todo.Select(x => x.Key + " " + x.Value)); }
}

// CAMBIO DE FLUJO: cada pantalla del juego es un texto (common\script\flow\Nodo.json) que dice a que pantalla se va con cada evento.
// "flujo = TopMenu/TopMenu.proceed+return > Match/MatchDirectReplay" arma una copia de ese texto con otro destino y se la entrega al juego
// por Sider SOLO mientras dura el pedido. Una pantalla de destino que no existe deja el juego quieto para siempre: por eso el destino
// tiene que estar en flujo\nodos.txt y la copia sale del original (flujo\originales\Nodo.json) cambiando unicamente el destino.
static class Flujo
{
    static readonly Regex forma = new Regex(@"^([A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*)\.([A-Za-z0-9_]+(?:\+[A-Za-z0-9_]+)*)\s*>\s*([A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*)$");
    public static bool EsDeFlujo(string rutaJuego) { return rutaJuego.Replace('/', '\\').ToLowerInvariant().Contains("script\\flow\\"); }
    static bool Es(string a, string b) { return string.Equals(a, b, StringComparison.OrdinalIgnoreCase); }
    static bool Empieza(string a, string b) { return a.StartsWith(b, StringComparison.OrdinalIgnoreCase); }
    public static string Revisar(string v)
    {
        var m = forma.Match(v); if (!m.Success) throw new Aviso("Un cambio de flujo se pide asi: flujo = Pantalla.evento+otro_evento > Pantalla de destino    (no entiendo: " + v + ")");
        string nodo = m.Groups[1].Value, dest = m.Groups[3].Value;
        if (EsOnline(nodo) || EsOnline(dest)) throw new Aviso("No se cambia el flujo de las pantallas online: " + v);
        if (Es(nodo, dest)) throw new Aviso("Una pantalla no puede mandarse a si misma: " + v);
        // todo el arranque (titulo y cargas de lo guardado) queda como es: sin eso el juego no carga los datos y despues puede guardar encima
        if (Empieza(nodo, "Intro/") || Empieza(nodo, "FirstFlow/") || Empieza(nodo, "StrmInstall/") || Es(nodo, "PreStartup") || Es(nodo, "ProcRoot"))
            throw new Aviso("La pantalla de titulo y las cargas del arranque no se saltean: sin ellas el juego no carga los datos guardados y despues puede guardar encima de la configuracion.");
        var ev = m.Groups[2].Value.Split('+'); if (ev.Distinct().Count() != ev.Length) throw new Aviso("Un evento esta dos veces: " + v);
        return nodo + "." + m.Groups[2].Value + " > " + dest;
    }
    static bool EsOnline(string n) { return Empieza(n, "Online/") || n.IndexOf("myclub", StringComparison.OrdinalIgnoreCase) >= 0; }
    public static string Nodo(string v) { return v.Substring(0, v.IndexOf('.')); }
    public static string Destino(string v) { return v.Substring(v.IndexOf('>') + 1).Trim(); }
    static string[] Eventos(string v) { int a = v.IndexOf('.'), b = v.IndexOf('>'); return v.Substring(a + 1, b - a - 1).Trim().Split('+'); }

    // arma los archivos cambiados (uno por pantalla) y devuelve los renglones "archivo = ..." para el pedido
    public static List<string> Armar(string dir, IEnumerable<string> cambios, long serie)
    {
        var o = new List<string>(); string raiz = Path.Combine(dir, "flujo"), lista = Path.Combine(raiz, "nodos.txt"), salida = Path.Combine(raiz, "armado");
        cambios = cambios.ToList(); if (!cambios.Any()) return o;   // sin cambio de flujo no se toca ni se pide nada de esto
        if (!File.Exists(lista)) throw new Aviso("Falta " + lista + " (la lista de pantallas del juego): sin ella no cambio el flujo.");
        var nodos = new HashSet<string>(File.ReadAllLines(lista).Select(x => x.Trim()).Where(x => x != ""), StringComparer.Ordinal);
        var lat = Encoding.GetEncoding(28591);   // byte por byte: lo que no se cambia queda identico
        var hechos = new List<KeyValuePair<string, string>>(); var vistos = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var g in cambios.GroupBy(Nodo))   // primero se arma y se revisa TODO; recien despues se escribe
        {
            // el nombre tiene que estar escrito igual que en la lista (mayusculas incluidas): Windows abriria el original aunque no coincida
            if (!nodos.Contains(g.Key)) throw new Aviso("La pantalla \"" + g.Key + "\" no esta en la lista de pantallas del juego (se escribe igual, con sus mayusculas). No cambio nada.");
            string orig = Path.Combine(Path.Combine(raiz, "originales"), g.Key.Replace('/', Path.DirectorySeparatorChar) + ".json");
            if (!File.Exists(orig)) throw new Aviso("Falta el original de la pantalla " + g.Key + " (" + orig + "): sin el no la cambio.");
            string t = lat.GetString(File.ReadAllBytes(orig));
            foreach (var c in g)
            {
                string dest = Destino(c); if (!nodos.Contains(dest)) throw new Aviso("La pantalla de destino \"" + dest + "\" no esta en la lista de pantallas del juego: el juego quedaria quieto para siempre. No cambio nada.");
                foreach (var ev in Eventos(c))
                {
                    if (!vistos.Add(g.Key + "." + ev)) throw new Aviso("El evento \"" + ev + "\" de " + g.Key + " esta pedido dos veces. No cambio nada.");
                    var re = new Regex("(\"" + Regex.Escape(ev) + "\"\\s*:\\s*\\{[^{}]*?\"to\"\\s*:\\s*\")([^\"]*)(\")");
                    if (re.Matches(t).Count != 1) throw new Aviso("La pantalla " + g.Key + " no tiene el evento \"" + ev + "\" (o lo tiene mas de una vez). No cambio nada.");
                    t = re.Replace(t, x => x.Groups[1].Value + dest + x.Groups[3].Value);
                }
            }
            string afuera = Path.GetFullPath(Path.Combine(salida, serie + "_" + g.Key.Replace('/', '.') + ".json"));
            if (afuera.Any(ch => ch > 126 || ch < 32)) throw new Aviso("La carpeta del Estudio no puede tener acentos ni letras raras (Sider no la abre): " + afuera);
            hechos.Add(new KeyValuePair<string, string>(afuera, t));
            o.Add("archivo = common\\script\\flow\\" + g.Key.Replace('/', '\\').ToLowerInvariant() + ".json > " + afuera);
        }
        Directory.CreateDirectory(salida);
        foreach (var f in Directory.GetFiles(salida, "*.json")) { try { if ((DateTime.UtcNow - File.GetLastWriteTimeUtc(f)).TotalHours > 24) File.Delete(f); } catch (IOException) { } catch (UnauthorizedAccessException) { } }
        foreach (var h in hechos) File.WriteAllBytes(h.Key, lat.GetBytes(h.Value));
        if (o.Count > 0) o.Add("anotar = script\\flow\\");   // que quede en sider.log que pantallas pidio el juego
        return o;
    }
}

class Paso { public string Nodo, Hasta = ""; public bool Opcional, Fin; public int HastaVeces = 4, HastaEspera; public List<KeyValuePair<string, int>> Botones = new List<KeyValuePair<string, int>>(); }
class Camino   // la lista ORDENADA de pantallas por las que pasa el juego y que se aprieta en cada una
{
    public readonly List<Paso> Pasos = new List<Paso>(); public readonly HashSet<string> Lentas = new HashSet<string>();
    public Camino(string ruta)
    {
        string arch = Path.GetFileName(ruta); int n = 0;
        foreach (var l in File.ReadAllLines(ruta, Encoding.UTF8))
        {
            n++; string s = l.Trim(); int c = s.IndexOf(';'); if (c >= 0) s = s.Substring(0, c).Trim(); if (s == "" || s[0] == '#') continue;
            var p = s.Split('|').Select(x => x.Trim()).ToArray(); string donde = arch + ", renglon " + n + ": ";
            if (p.Length < 2 || p[0] == "" || p[1] == "") throw new Aviso(donde + "va \"pantalla | botones | espera\"");
            if (Pasos.Count > 0 && Pasos[Pasos.Count - 1].Fin) throw new Aviso(donde + "despues de FIN no va nada");
            bool opc = p[0][0] == '?'; string nodo = opc ? p[0].Substring(1).Trim() : p[0], que = p[1].ToUpperInvariant(); int ms = 350;
            if (p.Length > 2 && p[2] != "" && (!int.TryParse(p[2], out ms) || ms < 0 || ms > 60000)) throw new Aviso(donde + "la espera va en milisegundos (0 a 60000)");
            if (que == "ESPERAR") { if (p.Length > 2) throw new Aviso(donde + "ESPERAR no lleva nada mas"); Lentas.Add(nodo); continue; }
            // cuarta columna: "hasta=repeticion" = una pantalla con pasos que el juego no informa (una lista de archivos, un cartel): se aprieta
            // y se mira si ya aparecio la repeticion; si no, se aprieta otra vez (hasta "veces=N", 4 si no se dice)
            // (01/01) "hasta=partido" = lo mismo esperando un partido cargado; "espera=S" = cuantos segundos se espera la escena despues del
            // ultimo boton (si no se dice, espera_escena de estudio.ini). Las pantallas puestas como ESPERAR pueden pasar mientras tanto
            string hasta = ""; int veces = 4, espera = 0;
            if (p.Length > 3) foreach (var x in p[3].ToLowerInvariant().Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries))
            {
                if (x == "hasta=repeticion" || x == "hasta=partido") hasta = x.Substring(6);
                else if (x.StartsWith("veces=", StringComparison.Ordinal) && int.TryParse(x.Substring(6), out veces) && veces >= 1 && veces <= 12) { }
                else if (x.StartsWith("espera=", StringComparison.Ordinal) && int.TryParse(x.Substring(7), out espera) && espera >= 5 && espera <= 600) { }
                else throw new Aviso(donde + "en la cuarta columna va \"hasta=repeticion\" o \"hasta=partido\" y, si hace falta, \"veces=N\" (1 a 12) y \"espera=S\" (5 a 600 segundos)");
            }
            if (p.Length > 4) throw new Aviso(donde + "sobran columnas");
            if (p.Length > 3 && hasta == "") throw new Aviso(donde + "\"veces\" y \"espera\" solo van junto con \"hasta=repeticion\" o \"hasta=partido\"");
            if (hasta != "" && (p.Length < 3 || p[2] == "")) ms = 6000;
            var u = Pasos.Count > 0 ? Pasos[Pasos.Count - 1] : null;
            if (u == null || u.Nodo != nodo || u.Opcional != opc || que == "FIN" || hasta != "" || u.Hasta != "") Pasos.Add(u = new Paso { Nodo = nodo, Opcional = opc, Hasta = hasta, HastaVeces = veces, HastaEspera = espera });
            if (que == "FIN") { if (hasta != "") throw new Aviso(donde + "FIN no lleva \"hasta\""); u.Fin = true; continue; }
            foreach (var b in p[1].ToUpperInvariant().Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries)) { if (b != "SALTAR") Juego.Boton(b); u.Botones.Add(new KeyValuePair<string, int>(b, ms)); }
        }
        if (Pasos.Count == 0 || !Pasos[Pasos.Count - 1].Fin) throw new Aviso(arch + ": tiene que terminar con \"pantalla | FIN\"");
    }
    // la misma pantalla en dos lugares del camino (no cuenta el FIN pegado a un paso "hasta" de la misma pantalla: es el mismo lugar)
    public bool Repetida(string nodo)
    {
        int n = 0; for (int i = 0; i < Pasos.Count; i++) if (Pasos[i].Nodo == nodo && !(Pasos[i].Fin && i > 0 && Pasos[i - 1].Nodo == nodo && Pasos[i - 1].Hasta != "")) n++;
        return n > 1;
    }
    // el paso que toca en esta pantalla, sabiendo cual fue el ultimo hecho (-1 = recien empieza); -1 = ninguno
    public int Toca(string nodo, int hecho)
    {
        if (hecho < 0) return Pasos.FindIndex(x => x.Nodo == nodo);   // al empezar se engancha donde este el juego
        for (int j = hecho + 1; j < Pasos.Count; j++) { if (Pasos[j].Nodo == nodo) return j; if (!Pasos[j].Opcional) break; }
        return -1;
    }
}

class Juego
{
    public readonly string Dir; public readonly Ini Cfg; public readonly Mod P; readonly string proceso, sider; readonly int esperaVentana, latidoSeg, esperaPantalla; long logDesde; DateTime latidoT;
    static readonly bool Windows = Environment.OSVersion.Platform == PlatformID.Win32NT;

    public Juego(string dir)
    {
        Dir = dir; string f = Path.Combine(dir, "estudio.ini"); Cfg = File.Exists(f) ? new Ini(f) : new Ini();
        P = new Mod(int.Parse(Cfg.Uno("puerto", "21021"))); proceso = Cfg.Uno("proceso", "PES2021"); sider = Cfg.Uno("sider"); esperaVentana = int.Parse(Cfg.Uno("espera_ventana", "180")); latidoSeg = int.Parse(Cfg.Uno("latido", "15")); esperaPantalla = int.Parse(Cfg.Uno("espera_pantalla", "90")); esperaEscena = int.Parse(Cfg.Uno("espera_escena", "60"));
    }
    public string En(string carpeta, string nombre)
    {
        string r = Path.IsPathRooted(nombre) ? nombre : Path.Combine(Path.Combine(Dir, carpeta), nombre); if (!Path.HasExtension(r)) r += ".txt";
        if (!File.Exists(r) && File.Exists(nombre)) r = Path.GetFullPath(nombre);
        if (!File.Exists(r)) throw new Aviso("No encuentro " + r); return r;
    }
    public string[] Lista(string carpeta) { string d = Path.Combine(Dir, carpeta); return Directory.Exists(d) ? Directory.GetFiles(d, "*.txt").Select(Path.GetFileNameWithoutExtension).Where(x => !x.StartsWith("LEEME", StringComparison.OrdinalIgnoreCase)).OrderBy(x => x).ToArray() : new string[0]; }

    // ---------------------------------------------------------------- que cargar (pedido para Estudio.lua)
    string RutaPedido { get { if (sider == "" || !Directory.Exists(sider)) throw new Aviso("Falta en estudio.ini la carpeta de Sider (sider = ...)."); return Path.Combine(Path.Combine(sider, "estudio"), "pedido.txt"); } }
    string RegistroSider { get { return Path.Combine(sider, "sider.log"); } }
    static long Hora() { return (long)(DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalSeconds; }
    static void Escribir(string ruta, string texto)   // de una sola vez: el Lua nunca lee medio archivo
    {
        string n = ruta + "." + Process.GetCurrentProcess().Id + ".nuevo"; File.WriteAllText(n, texto, new UTF8Encoding(false));
        for (int i = 0; ; i++)
        {
            try { if (File.Exists(ruta)) File.Replace(n, ruta, null); else File.Move(n, ruta); return; }
            catch (IOException) { if (i >= 40) throw new Aviso("No pude escribir " + ruta + " (otro programa lo tiene abierto)."); Thread.Sleep(50); }   // Sider lo esta leyendo justo ahora: se reintenta
        }
    }
    // En un modo online, o si el mod no puede saber en que modo esta el juego (otro exe), no se carga nada
    bool Online() { if (!P.Vive()) return false; var p = P.Pantalla(); return p.Online || p.Modo < 0; }
    // para las listas de pruebas: con una DLL sin la parte del Estudio no se puede saber, y se sigue como siempre lo hizo el control remoto
    public void NoOnline() { if (P.Hay("/api/pantalla") && P.Pantalla().Online) throw new Aviso("El juego esta en un modo online: no toco nada."); }
    readonly object candado = new object();   // el pedido lo escriben el trabajo en curso y el reloj de la ventana: de a uno
    public void Cargar(Pedido p, bool conCamino = false)
    {
        // un cambio de flujo solo se pone dentro de una escena con camino: ahi se sabe cuando sacarlo
        if (!conCamino && p.Datos.Varios("flujo").Any()) throw new Aviso("El cambio de flujo solo se puede pedir dentro de una escena con su camino (escenas\\NOMBRE.txt), no suelto: quedaria puesto sin nadie que lo saque.");
        RevisarEstadio(p);
        string r = RutaPedido; if (Online()) throw new Aviso("El juego esta en un modo online (o el mod no puede saber en que modo esta): no se carga nada.");
        lock (candado)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(r)); logDesde = Largo(RegistroSider);
            long serie = Serie(); var extra = Flujo.Armar(Dir, p.Datos.Varios("flujo"), serie);   // si el cambio de flujo no se puede armar, salta aca y no se escribe nada
            Escribir(r, p.Texto(Hora() + 90, serie, extra)); latidoT = DateTime.UtcNow;
            conFlujo = extra.Count > 0 ? p : null; flujoDestinos = new HashSet<string>(p.Datos.Varios("flujo").Select(Flujo.Destino));
            // con varios cambios en cadena el cambio se saca recien en el ULTIMO destino (uno que no es a su vez una pantalla cambiada): si se
            // sacara en uno del medio, esa pantalla leeria su archivo de fabrica y el juego iria a un menu
            var fuentes = new HashSet<string>(p.Datos.Varios("flujo").Select(Flujo.Nodo)); flujoDestinos.ExceptWith(fuentes);
            seqCarga = -1; try { if (P.Vive() && P.Hay("/api/pantalla")) seqCarga = P.Pantalla().Seq; } catch (WebException) { } catch (Aviso) { }
            anotadoAntes = new List<string>(); flujoJuego = extra.Where(x => x.StartsWith("archivo", StringComparison.Ordinal)).Select(x => { int a = x.IndexOf('=') + 1; return x.Substring(a, x.IndexOf('>') - a).Trim(); }).ToList();
        }
        Thread.Sleep(1200);   // Estudio.lua lo relee una vez por segundo
        Obra.Decir("Pedido al juego: " + p);
    }
    // (01/01) Agustin: "cargo pero sin estadio". Un numero que el juego tiene en su lista pero sin modelo (el 9 en su instalacion: es un lugar que llena
    // Stadium Server) carga el partido todo blanco. estadios.txt = los que tienen modelo en los cpk de ESTA instalacion; sin ese archivo no se revisa
    void RevisarEstadio(Pedido p)
    {
        int n; string f = Path.Combine(Dir, "estadios.txt"); if (!int.TryParse(p.Datos.Uno("estadio"), out n) || !File.Exists(f)) return;
        var hay = new List<int>(); foreach (var l in File.ReadAllLines(f)) { string s = l.Trim(); int c = s.IndexOf(';'); if (c >= 0) s = s.Substring(0, c); foreach (var x in s.Split(new[] { ' ', '\t', ',' }, StringSplitOptions.RemoveEmptyEntries)) { int v; if (int.TryParse(x, out v)) hay.Add(v); } }
        if (hay.Count > 0 && !hay.Contains(n)) throw new Aviso("El estadio " + n + " no tiene modelo en tu juego: el partido cargaria sin estadio. Sin \"estadio\" (o con estadio=local) va el del equipo local. Con modelo hay: " + string.Join(" ", hay.OrderBy(x => x)));
    }
    static long Serie() { return (long)(DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalMilliseconds; }   // en milisegundos: dos pedidos nunca comparten numero
    // El cambio de flujo se saca apenas el juego paso por ahi (o si el camino se corta): si quedara puesto, al salir de la escena el juego
    // volveria a entrar solo. Lo demas del pedido sigue, con otro numero de serie para que Sider no recuerde el archivo cambiado.
    int esperaEscena = 60;
    Pedido conFlujo; HashSet<string> flujoDestinos = new HashSet<string>(); long seqCarga = -1;   // seqCarga: la pantalla que habia al pedir (-1 = el juego estaba cerrado)
    List<string> anotadoAntes = new List<string>(), flujoJuego = new List<string>();   // lo que Sider anoto antes de sacar el cambio de flujo (el pedido nuevo lo taparia)
    public bool FlujoPuesto { get { return conFlujo != null; } }
    public void SoltarFlujo()
    {
        lock (candado)
        {
            if (conFlujo == null) return; var p = conFlujo;
            if (sider == "" || !File.Exists(RutaPedido)) { conFlujo = null; return; }
            try { anotadoAntes = Anotado(); } catch (Exception) { }   // es solo para contar despues que cargo el juego
            try { Escribir(RutaPedido, p.SoloFlujo ? "vence = 0\r\n" : p.Texto(Hora() + 90, Serie())); }
            catch (Exception x) { throw new Aviso("NO pude sacar el cambio de flujo del pedido (" + x.Message + "). Cerra el Estudio: el cambio vence solo a los 90 segundos. Hasta entonces no salgas de la repeticion."); }
            conFlujo = null; latidoT = DateTime.UtcNow;   // recien ahora: si no se pudo escribir, sigue contando como puesto
        }
        Obra.Decir("  cambio de flujo sacado: los menus del juego vuelven a ser los de siempre");
    }
    public void Soltar()   // saca el pedido y "desenchufa" el mando fingido
    {
        lock (candado) { conFlujo = null; if (sider != "" && File.Exists(RutaPedido)) Escribir(RutaPedido, "vence = 0\r\n"); }
        try { if (P.Vive()) P.Pedir("/api/mando?b=0", ""); } catch (WebException) { }
    }
    // El pedido vale 90 segundos. Mientras el Estudio trabaja lo renueva; en un modo online lo suelta
    public void Latido()
    {
        bool online = false, huerfano = false;
        lock (candado)
        {
            if (sider == "" || (DateTime.UtcNow - latidoT).TotalSeconds < latidoSeg) return; latidoT = DateTime.UtcNow;
            string r = RutaPedido; if (!File.Exists(r)) return; var l = File.ReadAllLines(r); if (l.Length < 2 || l[0] == "vence = 0") return;
            long v; if (!l[0].StartsWith("vence = ", StringComparison.Ordinal) || !long.TryParse(l[0].Substring(8), out v) || v < Hora()) return;   // un pedido vencido no se revive
            // un cambio de flujo que no puso este programa en esta corrida (quedo de un Estudio que se cerro mal, o de otro abierto): se saca, nunca se renueva
            if (conFlujo == null && l.Any(x => x.TrimStart().StartsWith("archivo", StringComparison.OrdinalIgnoreCase) && Flujo.EsDeFlujo(x)))
            { Escribir(r, "vence = 0\r\n"); huerfano = true; }
            else
            online = Online();
            var pdv = partido;
            if (!online && !huerfano && conFlujo != null && pdv != null && !partidoPuesto)
            {   // (01/01) el flujo cambiado del partido directo solo se renueva si el mod sigue esperando para poner los equipos (y se rearma si le queda poco).
                // Si el mod no contesta no se renueva (vence solo antes que el mod); si dejo de esperar, el cambio se saca ya
                string est;
                try { EstadoPartido(pdv, out est); } catch (WebException) { return; } catch (IOException) { return; }
                if (est == "fallo" && pdv.Directo) return;   // lo saca VigilarPartido, cuando el juego ya entro a MatchMenuEnd
                if (est != "armado" && est != "puesto") { SoltarFlujo(); return; }
            }
            if (!online && !huerfano) { l[0] = "vence = " + (Hora() + 90); Escribir(r, string.Join("\r\n", l) + "\r\n"); }
        }
        if (huerfano) { Obra.Decir("OJO: habia un cambio de flujo puesto que no era de esta corrida (un Estudio que se cerro mal, u otro Estudio abierto). Lo saque."); return; }
        if (online) { Soltar(); Obra.Decir("El juego entro a un modo online (o ya no se sabe el modo): solte el pedido."); }
    }
    static long Largo(string f) { return File.Exists(f) ? new FileInfo(f).Length : 0; }
    public List<string> Anotado()   // lo que anoto Estudio.lua en sider.log desde el ultimo pedido
    {
        var o = new List<string>(); if (sider == "" || !File.Exists(RegistroSider)) return o;
        using (var s = new FileStream(RegistroSider, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
        {
            if (logDesde <= s.Length) s.Position = logDesde;   // si ahora es mas corto, Sider empezo un registro nuevo: se lee entero
            using (var r = new StreamReader(s, Encoding.UTF8)) for (string l; (l = r.ReadLine()) != null; ) { int i = l.IndexOf("ESTUDIO ", StringComparison.Ordinal); if (i >= 0) o.Add(l.Substring(i + 8)); }
        }
        int k = o.FindLastIndex(l => l.StartsWith("pedido nuevo", StringComparison.Ordinal)); if (k > 0) o.RemoveRange(0, k);   // solo lo del ultimo pedido
        return o;
    }
    void ContarCargado(Pedido p)
    {
        var a = anotadoAntes.Concat(Anotado()).Distinct().ToList(); if (!a.Any(l => l.StartsWith("pedido nuevo", StringComparison.Ordinal) || l.StartsWith("entrega", StringComparison.Ordinal) || l.StartsWith("estadio", StringComparison.Ordinal)))
        { Obra.Decir("OJO: en sider.log no aparece Estudio.lua. Sin ese modulo el juego no carga lo pedido."); return; }
        var dados = a.Where(l => l.StartsWith("entrega ", StringComparison.Ordinal)).Select(l => { int i = l.IndexOf(" <- ", StringComparison.Ordinal); return i < 0 ? l.Substring(8) : l.Substring(8, i - 8); }).ToList();
        foreach (var adentro in flujoJuego)
        {
            if (dados.Contains(adentro)) { Obra.Decir("El juego cargo tu archivo: " + adentro); continue; }
            // si el juego lo pidio con otra forma de nombre, queda anotado ("pide ...") y se dice cual es, para corregirlo sin adivinar
            string cola = adentro.Substring(adentro.IndexOf('\\') + 1), otro = a.Where(l => l.StartsWith("pide ", StringComparison.Ordinal) && l.EndsWith(cola, StringComparison.Ordinal)).Select(l => l.Substring(5)).FirstOrDefault(x => x != adentro);
            Obra.Decir("OJO, el juego NO recibio el archivo de flujo " + adentro + ": el cambio de flujo no actuo. " + (otro != null ? "El juego lo pide con este nombre: " + otro : "El juego no lo pidio en este rato (lo tenia leido de antes, o no paso por esa pantalla)."));
        }
        foreach (var v in p.Datos.Varios("archivo"))
        {
            string adentro = v.Substring(0, v.IndexOf('>')).Trim();
            bool si = dados.Any(x => x == adentro || x.EndsWith("\\" + adentro, StringComparison.Ordinal));
            Obra.Decir((si ? "El juego cargo tu archivo: " : "OJO, el juego NO pidio este archivo en esta escena: ") + adentro);
        }
        if (p.Datos.Varios("carpeta").Any()) Obra.Decir("Archivos entregados desde tus carpetas y pedidos: " + dados.Count);
    }

    // ---------------------------------------------------------------- que esta puesto y que falta, pieza por pieza
    // cuidado de la placa: por debajo de esto no se alterna la imagen original ni se apaga un shader. Mal escrito = 15; nunca menos de 5
    public double FpsMinimo()
    {
        double v; if (!double.TryParse(Cfg.Uno("fps_minimo", "15").Replace(',', '.'), NumberStyles.Float, Mod.Inv, out v) || double.IsNaN(v) || double.IsInfinity(v)) v = 15;
        return Math.Max(5, v);
    }
    public bool PruebaAbierta() { try { return P.Vive() && Mod.Num(P.Datos(), "prueba") != 0; } catch (WebException) { return false; } }
    public List<string> Revisar()
    {
        var o = new List<string>(); Action<bool, string, string> p = (ok, si, no) => o.Add(ok ? "bien   " + si : "FALTA  " + no);
        p(File.Exists(Path.Combine(Dir, "estudio.ini")), "estudio.ini", "estudio.ini al lado del programa (copiar el de ejemplo)");
        bool hayS = sider != "" && Directory.Exists(sider);
        p(hayS, "carpeta de Sider: " + sider, sider == "" ? "en estudio.ini, la carpeta de Sider (sider = ...): sin eso no se le puede pedir al juego que cargue cosas" : "la carpeta de Sider de estudio.ini no existe: " + sider);
        if (hayS)
        {
            p(File.Exists(Path.Combine(Path.Combine(sider, "modules"), "Estudio.lua")), "modules\\Estudio.lua", "copiar Estudio.lua a la carpeta modules de Sider");
            int cuantos, i = LugarModulo(out cuantos);
            if (i > -2) p(i == 0, "sider.ini: Estudio.lua es el primer modulo", i < 0 ? SinModulo(cuantos) : "en sider.ini Estudio.lua esta, pero no es el PRIMER lua.module: tiene que ir antes que los demas");
            else p(false, "", "no encuentro sider.ini en " + sider + " (o no se puede leer)");
        }
        foreach (var a in Cfg.Varios("abrir")) p(EsSteam(a) || File.Exists(a), "para abrir el juego: " + a, a.Contains("://") ? "estudio.ini, abrir: solo se aceptan direcciones steam://rungameid/NUMERO, no " + a : "estudio.ini, abrir: no existe " + a);
        if (!Cfg.Varios("abrir").Any()) o.Add("aviso  estudio.ini no dice como abrir el juego (abrir = ...): el Estudio espera a que este abierto");
        {
            string fl = Path.Combine(Dir, "flujo"); bool lista = File.Exists(Path.Combine(fl, "nodos.txt")); int orig = Directory.Exists(Path.Combine(fl, "originales")) ? Directory.GetFiles(Path.Combine(fl, "originales"), "*.json", SearchOption.AllDirectories).Length : 0;
            o.Add(lista && orig > 0 ? "bien   carga directa: lista de pantallas y " + orig + " archivos de flujo originales" : "aviso  carga directa: no esta la carpeta flujo (nodos.txt y originales, van en el paquete). Las escenas con \"flujo =\" no andan; lo demas si");
        }
        o.Add("       escenas: " + Lista("escenas").Length + ", caminos: " + Lista("caminos").Length + ", listas de pruebas: " + Lista("pruebas").Length);
        if (!P.Vive()) { o.Add(Corre() ? "aviso  el juego esta abierto pero el mod no contesta (todavia carga, o el panel esta apagado)" : "aviso  el juego esta cerrado: lo que sigue se revisa con el juego abierto"); return o; }
        bool est = P.Hay("/api/pantalla");
        p(est, "el mod trae la parte del Estudio (pantalla, mando, pausa)", "la DLL nueva del mod: la instalada no trae la parte del Estudio. Las fotos y las listas andan igual; llevar el juego solo y la pausa, no");
        if (est)
        {
            var q = P.Pantalla();
            p(q.Gancho, "nombre de la pantalla: " + q, "el mod no pudo engancharse al juego para leer la pantalla (otro exe, o motor = 0 en el ini)");
            p(P.Hay("/api/tiempo"), "control del tiempo de la repeticion (avanzar y retroceder exacto)", "la DLL instalada no trae el control del tiempo: las pruebas de avanzar / retroceder se saltean");
            o.Add(P.Hay("/api/escena") && P.Hay("/api/telon") ? "bien   partido directo sin menus y pantalla de carga" : "aviso  la DLL instalada no trae el partido directo ni la pantalla de carga (van en la DLL siguiente): las escenas con \"partido =\" no andan; lo demas si");
            if (P.Hay("/api/escena"))
            {
                o.Add(!Saltos() ? "aviso  la DLL instalada es la primera del partido directo: pasa por la pantalla previa y usa el mando fingido. La siguiente entra directo" : OriginalesDirecto() ? "bien   partido sin la pantalla previa, titulo y menu principal pasados por el mod, orden \"salir\"" : "aviso  faltan ExhibiChangeCompeDesignKind.json y MatchMenuEnd.json en flujo\\originales: el partido directo pasa por la pantalla previa");
                o.Add(File.Exists(Path.Combine(Dir, "estadios.txt")) ? "bien   lista de estadios con modelo (estadios.txt)" : "aviso  falta estadios.txt: un numero de estadio sin modelo no se puede avisar antes de cargar");
            }
            if (q.Online) o.Add("aviso  el juego esta en un modo online: el Estudio no toca nada");
            else if (q.Modo < 0) o.Add("aviso  el mod no puede leer en que modo esta el juego: no puede saber si es un modo online. No se carga nada por Sider; no usar las listas en modos online");
        }
        p(P.Hay("/api/repcam"), "camara real de la repeticion (baja / alta)", "la DLL instalada no trae la camara real de la repeticion");
        Dictionary<string, string> d;
        try { d = P.Datos(); } catch (WebException) { o.Add("aviso  el juego no esta dibujando (minimizado o cargando): lo que sigue no se pudo mirar"); return o; }
        int t = Temperatura();
        o.Add("       escena: " + Mod.Txt(d, "escena") + ", placa " + Mod.Placa(d) + (t > 0 ? ", " + t + " grados" : "") + ", shaders fallidos " + Mod.Txt(d, "shaders_fallidos"));
        var d2 = P.Datos(); Thread.Sleep(700); var d3 = P.Datos(); double f = (Mod.Num(d3, "cuadro") - Mod.Num(d2, "cuadro")) / Math.Max(1e-3, Mod.Num(d3, "hora") - Mod.Num(d2, "hora"));
        double min = FpsMinimo();
        o.Add((f >= min ? "bien   " : "aviso  ") + f.ToString("0", Mod.Inv) + " cuadros por segundo" + (f >= min ? "" : ": la placa esta al tope en esta toma. Las pruebas con bypass o sin_shader se saltean (menos de " + min.ToString("0", Mod.Inv) + ")"));
        if (Mod.Num(P.Json("/api/ping"), "bypass") != 0) o.Add("aviso  el mod esta mostrando la imagen original (bypass)");
        return o;
    }

    // ---------------------------------------------------------------- abrir y cuidar
    bool Corre() { return Process.GetProcessesByName(proceso).Length > 0; }
    static bool EsSteam(string a) { return Regex.IsMatch(a, @"^steam://rungameid/[0-9]{1,10}$"); }
    // una marca de "esta vez que se abrio el juego" (la hora en que arranco su proceso); "" si no se puede saber
    public string Sesion()
    {
        string f = Cfg.Uno("sesion_fija"); if (f != "") return f;   // solo para las pruebas automaticas
        Process[] p = new Process[0];
        try { p = Process.GetProcessesByName(proceso); return p.Length == 0 ? "" : p.Min(x => x.StartTime).ToUniversalTime().ToString("yyyyMMddHHmmss"); }
        // abierto desde un programa de administrador (Dream Patch Switcher), Windows no deja leer la hora de arranque: queda el numero de proceso
        catch (Exception) { return p.Length == 0 ? "" : "proceso" + p.Min(x => x.Id); }
    }
    public bool Abierto { get { return P.Vive() || Corre(); } }
    // que dice sider.ini de Estudio.lua: -2 no se pudo leer, -1 no esta, 0 es el primero, 1 o mas = su lugar
    int LugarModulo(out int cuantos)
    {
        cuantos = 0; string ini = sider == "" ? "" : Path.Combine(sider, "sider.ini"); if (ini == "" || !File.Exists(ini)) return -2;
        try
        {
            var mods = File.ReadAllLines(ini, Encoding.GetEncoding(1252)).Select(x => x.Trim()).Where(x => x.StartsWith("lua.module", StringComparison.OrdinalIgnoreCase)).Select(x => x.Substring(x.IndexOf('=') + 1).Trim().Trim('"')).ToList();
            cuantos = mods.Count; return mods.FindIndex(x => x.Equals("Estudio.lua", StringComparison.OrdinalIgnoreCase));
        }
        catch (IOException) { return -2; } catch (UnauthorizedAccessException) { return -2; }
    }
    string SinModulo(int cuantos)
    {
        bool esta = File.Exists(Path.Combine(Path.Combine(sider, "modules"), "Estudio.lua"));
        return "Estudio.lua NO esta en sider.ini (hoy trae " + cuantos + " modulos)" + (esta ? ", pero el archivo si esta en modules: alguien repuso sider.ini (Dream Patch Switcher lo hace con \"Aplicar base\")" : "") + ". Sin ese renglon el juego no carga lo que pide el Estudio. Con el juego cerrado va lua.module = \"Estudio.lua\", primero de la lista";
    }
    public void Abrir()
    {
        bool cerrado = !P.Vive(); string boton = Cfg.Uno("abrir_boton").Trim(), lanzador = "";
        if (cerrado && !Corre())
        {
            var q = Cfg.Varios("abrir").ToList(); if (q.Count == 0) throw new Aviso("El juego esta cerrado y estudio.ini no dice como abrirlo (abrir = ...).");
            foreach (var a in q)
            {
                // (01/01) "abrir = steam://rungameid/1259970" abre el juego por Steam. Un programa que ya esta abierto (Sider) no se abre dos veces
                if (EsSteam(a)) { Obra.Decir("Abriendo el juego por Steam"); Process.Start(new ProcessStartInfo(a) { UseShellExecute = true }); Obra.Dormir(2500); continue; }
                if (!File.Exists(a)) throw new Aviso("No encuentro " + a + " (estudio.ini, abrir)");
                string nom = lanzador = Path.GetFileNameWithoutExtension(a);
                if (Process.GetProcessesByName(nom).Length > 0) { Obra.Decir(Path.GetFileName(a) + " ya esta abierto"); continue; }
                Obra.Decir("Abriendo " + Path.GetFileName(a));
                try { Process.Start(new ProcessStartInfo(a) { WorkingDirectory = Path.GetDirectoryName(a), UseShellExecute = true }); }
                catch (System.ComponentModel.Win32Exception e) { throw new Aviso("Windows no abrio " + Path.GetFileName(a) + " (" + e.Message + ")."); }
                // Sider tiene que estar andando ANTES de que nazca el juego: se espera a que su proceso exista (hasta 20 s) y un poco mas
                for (int i = 0; i < 40 && Process.GetProcessesByName(nom).Length == 0; i++) Obra.Dormir(500);
                Obra.Dormir(2500);
            }
        }
        // (01/01) Dream Patch Switcher no abre el juego solo: muestra una ventana con "Iniciar" y corre como administrador. Ese boton lo toca la persona:
        // se le avisa y se espera con paciencia (espera_boton, 15 minutos). Los 4 minutos del mod cuentan recien desde que el juego aparece
        bool falta = boton != "" && lanzador != "" && !Corre(); double paciencia = 900;
        if (falta) { double v; if (double.TryParse(Cfg.Uno("espera_boton", "900"), NumberStyles.Float, Mod.Inv, out v) && v >= 1) paciencia = v; Obra.Decir("TE TOCA A VOS: aprieta \"" + boton + "\" en la ventana de " + lanzador + ". Apenas el juego aparezca sigo solo."); }
        var tope = DateTime.UtcNow.AddSeconds(falta ? paciencia : 240); bool visto = false;
        while (!P.Vive())
        {
            bool hay = Corre(); if (visto && !hay) throw new Aviso("El juego se cerro mientras abria.");
            if (hay && !visto) { visto = true; tope = DateTime.UtcNow.AddMinutes(4); if (falta) Obra.Decir("El juego aparecio: espero a que cargue."); }
            if (DateTime.UtcNow > tope) throw new Aviso(falta && !visto ? "Nadie apreto \"" + boton + "\" en " + lanzador + " y el juego no se abrio. Cuando puedas, pedi la escena de nuevo." : "Pasaron 4 minutos y el mod no contesta (el juego abrio? el panel del mod esta prendido?)."); Latido(); Obra.Dormir(1000);
        }
        if (!cerrado) return;
        // recien abierto, el mod contesta antes de que el juego dibuje su primer cuadro
        for (var fin = DateTime.UtcNow.AddSeconds(90); ; Obra.Dormir(1000))
        {
            try { P.Datos(); break; } catch (Aviso) { } catch (WebException) { }
            if (!P.Vive() && !Corre()) throw new Aviso("El juego se cerro mientras abria.");
            if (DateTime.UtcNow > fin) { Obra.Decir("OJO: el juego abrio pero todavia no dibuja (esta minimizado?)."); break; }
            Latido();
        }
        int n; if (LugarModulo(out n) == -1) Obra.Decir("OJO: " + SinModulo(n) + ".");
    }
    DateTime tempT; int temp;
    public int Temperatura()   // de la placa, en grados; 0 = no se sabe
    {
        if ((DateTime.UtcNow - tempT).TotalSeconds < 10) return temp; tempT = DateTime.UtcNow; temp = 0; if (!Windows) return 0;
        try
        {
            using (var p = Process.Start(new ProcessStartInfo("nvidia-smi", "--query-gpu=temperature.gpu --format=csv,noheader") { UseShellExecute = false, RedirectStandardOutput = true, CreateNoWindow = true }))
            { string s = p.StandardOutput.ReadLine(); if (!p.WaitForExit(3000)) p.Kill(); int.TryParse((s ?? "").Trim(), out temp); }
        }
        catch (System.ComponentModel.Win32Exception) { } catch (InvalidOperationException) { }
        return temp;
    }
    public void Cuidar(Dictionary<string, string> d)   // entre prueba y prueba: parar a tiempo
    {
        Obra.Seguir(); Latido();
        double v = Mod.Num(d, "vram_mb"), tope = Mod.Num(d, "vram_tope_mb");
        if (tope > 0 && v > tope) throw new Aviso("La memoria de la placa se lleno (" + (int)v + " de " + (int)tope + " MB): paro aca.");
        if (Mod.Num(d, "menu") != 0) throw new Aviso("El menu del mod esta abierto: cerralo (Insert) y volve a empezar.");
        for (int i = 0; Temperatura() >= 83; i++)
        {
            if (i == 0) Obra.Decir("La placa esta a " + temp + " grados: espero a que baje."); if (i > 30) throw new Aviso("La placa sigue a " + temp + " grados: paro aca.");
            P.Datos(); Latido(); Obra.Dormir(10000);   // pedir los datos mantiene viva la prueba en el mod
        }
    }

    // ---------------------------------------------------------------- botones
    static readonly string[] Nombres = { "ARRIBA", "ABAJO", "IZQ", "DER", "START", "BACK", "L3", "R3", "LB", "RB", "", "", "A", "B", "X", "Y" };
    // "A", "LB+RB" o "A:800" (mantenido 800 ms) -> bits del mando y cuanto se mantiene
    public static KeyValuePair<int, int> Boton(string texto)
    {
        var p = texto.ToUpperInvariant().Split(':'); int b = 0, ms = 90;
        if (p.Length > 2 || (p.Length == 2 && (!int.TryParse(p[1], out ms) || ms < 40 || ms > 1500))) throw new Aviso("No entiendo \"" + texto + "\" (mantener: A:800, de 40 a 1500 ms)");
        foreach (var n in p[0].Split('+')) { int i = n == "" ? -1 : Array.IndexOf(Nombres, n); if (i < 0) throw new Aviso("No conozco el boton \"" + texto + "\". Son: " + string.Join(" ", Nombres.Where(x => x != ""))); b |= 1 << i; }
        return new KeyValuePair<int, int>(b, ms);
    }
    public static string Nombre(int bits) { return string.Join("+", Enumerable.Range(0, 16).Where(i => (bits >> i & 1) != 0 && Nombres[i] != "").Select(i => Nombres[i])); }

    // seq = el "seq" de la pantalla en la que hay que apretar: si la pantalla ya cambio NO aprieta y devuelve false (lo comprueba el propio mod, en el juego)
    public bool Apretar(string boton, long seq = -1)
    {
        var b = Boton(boton); bool dijo = false; int conVentana = 0;
        // (01/01, visto en el juego) dentro del partido el juego no lee el mando fingido: la pausa va por codigo (DLL final) y lo demas se avisa
        if (b.Key == 1 << 4 && PausaPorCodigo()) { var x = P.Pantalla(); if (x.Escena == "partido" && x.Nodo == "Match/MatchIdle") { if (seq >= 0 && x.Seq != seq) return false; string m = Pausar(); if (m != "") throw new Aviso("No pude poner la pausa: " + m + "."); return true; } }
        for (var tope = DateTime.UtcNow.AddSeconds(esperaVentana); ; )
        {
            Latido();
            var r = P.Json("/api/mando?b=" + b.Key + "&ms=" + b.Value + (seq >= 0 ? "&seq=" + seq : ""), ""); if (Mod.Num(r, "ok") != 0) return true;
            string e = Convert.ToString(r["error"]); if (e.StartsWith("la pantalla cambio", StringComparison.Ordinal)) return false;
            if (!e.StartsWith("el juego no miro", StringComparison.Ordinal)) throw new Aviso("No aprete " + boton + ": " + e);
            // el juego no esta leyendo el mando: suele ser porque hay otra ventana adelante
            if (TraerAdelante()) { if (++conVentana > 3) throw new Aviso("El juego no lee el mando fingido aca, ni con su ventana adelante" + (P.Pantalla().Escena == "partido" ? " (dentro del partido no lo mira: la pausa y salir van por el mod, los demas botones no se pueden)." : ".")); Obra.Dormir(700); continue; }
            if (DateTime.UtcNow > tope) throw new Aviso("El juego no lee el mando: su ventana tiene que estar adelante y no pude ponerla.");
            if (!dijo) { Obra.Decir("El juego no lee el mando con otra ventana adelante. Espero a que sueltes teclado y mouse 15 segundos para ponerlo adelante."); dijo = true; }
            Obra.Dormir(3000);
        }
    }

    // ---------------------------------------------------------------- llegar solo a la escena
    // En cada pantalla ya puesta hace el paso que toca. Antes de CADA boton comprueba que el juego sigue en esa pantalla: nunca aprieta a ciegas.
    public void Ir(string nombre)
    {
        var c = new Camino(En("caminos", nombre)); int hecho = -1; string antes = null; var tope = DateTime.UtcNow.AddMinutes(10); uint seqTope = 0; bool esperando = false;
        Func<Pantalla> mirar = () => { Latido(); var x = P.Pantalla(); Vigilar(x); return x; };   // el pedido se renueva tambien mientras se espera una carga larga
        for (;;)
        {
            Obra.Dormir(100); var p = mirar();
            if (!p.Gancho) throw new Aviso("El mod no puede leer en que pantalla esta el juego (mira PES21FX.log, renglones \"estudio:\").");
            if (p.Online) throw new Aviso("El juego esta en un modo online: no toco nada.");
            if (p.Seq != seqTope) { seqTope = p.Seq; tope = DateTime.UtcNow.AddMinutes(10); }
            if (DateTime.UtcNow > tope) Trabado(p, "pasaron 10 minutos sin que el juego saliera de esta pantalla");
            if (partido != null)
            {   // (01/01) partido directo: la llegada es el partido cargado, sin importar por que pantallas paso. Y si algo no avanza se corta enseguida
                if (partidoPuesto && Frenada()) { if (partido.Directo && !directoListo) VigilarDirecto(); Obra.Decir("  carga frenada donde se pidio"); return; }
                if (p.Escena == "partido") { if (!partidoPuesto) VigilarPartido(); if (partidoPuesto && partido.Directo && !directoListo) VigilarDirecto(); Obra.Decir("  partido cargado"); Obra.Decir("Llego: " + (p.Nodo == "" ? "partido" : p.Nodo)); return; }
                if (partidoPuesto)
                {
                    if (partido.Directo && !directoListo && (DateTime.UtcNow - puestoT).TotalSeconds > 45) Trabado(p, "el juego no termina de preparar el partido (si en un minuto no sigue solo, hay que cerrarlo)");
                    if ((DateTime.UtcNow - puestoT).TotalSeconds > 240) Trabado(p, p.Nodo == "Match/MatchIdle" ? "el juego dice que esta en el partido, pero en 4 minutos el mod no lo vio correr (una pausa, o la carga quedo quieta)" : "el partido no termino de cargar en 4 minutos");
                }
                else if (p.Seq > 0 && p.Nodo == "" && p.Hace > 25) Trabado(p, p.Nueva ? "el juego no dice en que pantalla esta" : "la DLL instalada no sabe leer bien las pantallas (falta la nueva)");
            }
            if (p.Nodo != antes) { Obra.Decir("  pantalla: " + (p.Nodo == "" ? "(ninguna todavia)" : p.Nodo)); antes = p.Nodo; }
            if (!p.Firme) continue;
            if (hecho < 0 && c.Repetida(p.Nodo)) Trabado(p, "esta pantalla aparece mas de una vez en el camino y no se desde cual seguir (lleva el juego al principio del camino)");
            int k = c.Toca(p.Nodo, hecho);
            if (k < 0) { if (Math.Min(p.Hace, p.QuietaHace) > (c.Lentas.Contains(p.Nodo) || partido != null && p.Nodo != "Intro/MenuTitle" && p.Nodo.StartsWith("Intro/", StringComparison.Ordinal) ? 300 : partido != null ? Math.Min(30, esperaPantalla) : esperaPantalla)) Trabado(p, "el camino no dice que hacer en esta pantalla"); continue; }
            var paso = c.Pasos[k];
            // (01/01, visto en el juego) Match/MatchIdle aparece con el partido TODAVIA cargando: el partido directo termina arriba, cuando corre de verdad
            if (paso.Fin && partido != null && partidoPuesto) { if (!esperando) { esperando = true; Obra.Decir("  el juego esta cargando el partido"); } continue; }
            if (paso.Fin) { Obra.Decir("Llego: " + p.Nodo); return; }
            if (paso.Hasta != "")
            {
                // dentro de esta pantalla el juego muestra cosas que no informa (lista de archivos, carteles): apretar y mirar si ya esta la escena
                // (la espera del renglon es cuanto se espera la escena despues de cada boton antes de apretar otra vez)
                // Nunca se aprieta si la pantalla cambio de nombre, si no esta puesta, o si la escena ya aparecio. Despues del ultimo boton
                // permitido NO se aprieta mas: solo se espera (espera_escena, 60 s) por si la repeticion tarda en cargar.
                // (01/01) Si la pantalla pasa a una de las puestas como ESPERAR (el juego esta cargando el partido) no se aprieta nada mas: se espera.
                int veces = 0, apretadas = 0; bool otra = false, paseo = false; Func<Pantalla, bool> esta = x => x.Escena == paso.Hasta || Frenada();
                Action<Pantalla> ver = q =>
                {
                    if (q.Seq == p.Seq || esta(q)) { p = q; return; }
                    if (c.Lentas.Contains(q.Nodo)) { p = q; paseo = true; } else otra = true;
                };
                while (!otra && !esta(p))
                {
                    if (veces >= paso.HastaVeces || paseo)
                    {
                        for (var fin = DateTime.UtcNow.AddSeconds(paso.HastaEspera > 0 ? paso.HastaEspera : esperaEscena); DateTime.UtcNow < fin && !esta(p); ) { Obra.Dormir(200); p = mirar(); }
                        if (!esta(p)) Trabado(p, "aprete " + string.Join(" ", paso.Botones.Select(x => x.Key)) + " " + apretadas + (apretadas == 1 ? " vez" : " veces") + " y no aparecio " + (paso.Hasta == "partido" ? "el partido" : "la " + paso.Hasta));
                        break;
                    }
                    foreach (var b in paso.Botones)
                    {
                        // antes de CADA boton: la misma pantalla, puesta y quieta hace un rato, y la escena todavia sin aparecer
                        for (int i = 0; i < 100 && !otra && !paseo && !esta(p) && !(p.Quieta && p.QuietaHace >= 0.8); i++) { Obra.Dormir(100); ver(mirar()); }
                        if (otra || paseo || esta(p)) break;
                        if (!p.Quieta) Trabado(p, "la pantalla no termina de ponerse");
                        // (01/01) el boton que arranca el partido solo se aprieta si los equipos los puso el mod: nunca sobre una pantalla previa que abrio otro
                        if (paso.Hasta == "partido" && partido != null && !partidoPuesto) { VigilarPartido(); if (!partidoPuesto) Trabado(p, "el juego esta en la pantalla previa a un partido que no armo el Estudio (no aprieto nada)"); }
                        if (!Avanzar(p, b.Key)) { var q = mirar(); if (esta(q)) p = q; else if (c.Lentas.Contains(q.Nodo)) { p = q; paseo = true; } else otra = true; break; }
                        apretadas++;
                        for (var fin = DateTime.UtcNow.AddMilliseconds(Math.Max(b.Value, 300)); DateTime.UtcNow < fin && !otra && !paseo && !esta(p); ) { Obra.Dormir(100); ver(mirar()); }
                        if (otra || paseo || esta(p)) break;
                    }
                    veces++;
                }
                if (esta(p))
                {
                    Obra.Decir("  " + (Frenada() ? "carga frenada donde se pidio" : paso.Hasta == "partido" ? "partido cargado" : paso.Hasta + " abierta") + (apretadas == 0 ? " (ya estaba)" : " (" + apretadas + (apretadas == 1 ? " boton)" : " botones)"))); hecho = k;
                    // si lo que sigue es el final, ya esta: aunque al abrirse la escena el juego le haya cambiado el nombre a la pantalla
                    if (k + 1 < c.Pasos.Count && c.Pasos[k + 1].Fin) { Obra.Decir("Llego: " + p.Nodo); return; }
                }
                continue;   // si la pantalla cambio, la vuelta siguiente decide
            }
            bool cambio = false; string apretado = string.Join(" ", paso.Botones.Select(x => x.Key));
            for (int vez = 0; !cambio && vez < (paso.Botones.Count == 1 ? 4 : 1); vez++)   // un solo boton se puede repetir; una lista no, porque ya quedo corrida
            {
                foreach (var b in paso.Botones)
                {
                    // entre boton y boton la pantalla puede estar moviendose (un cursor, una lista): se espera a que vuelva a estar puesta
                    for (int i = 0; i < 80 && !cambio; i++) { var q = mirar(); if (q.Seq != p.Seq) cambio = true; else if (q.Quieta) break; else Obra.Dormir(100); }
                    if (cambio || !Avanzar(p, b.Key)) { cambio = true; break; }
                    Obra.Dormir(b.Value);
                }
                for (int i = 0; i < 120 && !cambio; i++) { var q = mirar(); cambio = q.Seq != p.Seq || !q.Quieta; if (!cambio) Obra.Dormir(100); }
                if (!cambio && !P.Pantalla().Adelante && !TraerAdelante()) Obra.Decir("  (el juego no esta adelante y no reacciono a " + apretado + ")");
            }
            if (!cambio) Trabado(p, "aprete " + apretado + " y la pantalla no cambio");
            // espera a que pase a otra pantalla, o a que vuelva a quedar firme en la misma (un boton que no cambia de pantalla): ahi sigue con el paso que venga
            for (;;) { var q = mirar(); if (q.Seq != p.Seq || q.Firme) break; if (DateTime.UtcNow > tope) Trabado(p, "no termina de cambiar"); Obra.Dormir(100); }
            hecho = k;
        }
    }
    // SALTOS POR CODIGO (01/01). Agustin: "el estudio deberia ser capaz de saltarse la vista pulse una tecla", "y si no obligar al juego". El mod hace lo
    // mismo que hace el juego al apretar, sin mando fingido y sin que su ventana tenga que estar adelante. Con una DLL que no los trae, o si el salto no se
    // puede, se aprieta el boton como siempre ("SALTAR" en un camino = solo por codigo: en el menu principal un boton entraria a cualquier lado)
    bool? saltos; bool Saltos() { if (saltos == null) saltos = P.Hay("/api/escena") && P.Json("/api/escena").ContainsKey("directo"); return saltos.Value; }
    bool Avanzar(Pantalla p, string boton)
    {
        string que = p.Nodo == "Intro/MenuTitle" && boton == "A" ? "titulo" : p.Nodo == "TopMenu/TopMenuNew" && boton == "SALTAR" ? "menu" : p.Nodo == "Exhibition/ExhibiMatchMenu" && boton == "A" && partido != null ? "saque" : null, e = "";
        if (que != null && Saltos())
        {
            for (int i = 0; i < 3; i++)
            {
                var r = P.Json("/api/escena?salto=" + que, ""); if (Mod.Num(r, "ok") != 0) { Obra.Decir("  " + (que == "titulo" ? "titulo" : que == "menu" ? "menu principal" : "saque inicial") + ": pasado por el mod, sin mando"); return true; }
                e = Convert.ToString(r["error"]); if (P.Pantalla().Seq != p.Seq) return false; Obra.Dormir(700);
            }
            if (boton != "SALTAR") Obra.Decir("  (el mod no pudo pasar esta pantalla: " + e + "; aprieto " + boton + ")");
        }
        if (boton == "SALTAR") Trabado(p, e != "" ? e : "la DLL instalada no sabe salir sola del menu principal (falta la nueva). Con el juego en el titulo si funciona");
        return Apretar(boton, p.Seq);
    }
    // pide la pausa por codigo (la DLL contesta bien recien con el menu de pausa a la vista). "" = puesta
    bool PausaPorCodigo() { return Saltos() && P.Json("/api/escena").ContainsKey("pausa"); }
    string Pausar() { var r = P.Json("/api/escena?salto=pausa", ""); return Mod.Num(r, "ok") != 0 ? "" : Convert.ToString(r["error"]); }
    // Agustin: una forma de salir del partido al menu desde el programa. El mod pone la pausa por codigo (con una DLL anterior, START con el mando fingido) y hace "salir" + "si"
    public void Salir()
    {
        NoOnline(); saltos = null; var p = P.Pantalla(); if (p.Escena != "partido") throw new Aviso(p.Escena == "repeticion" ? "Hay una repeticion abierta: cerrala primero." : "No hay un partido abierto.");
        // solo amistosos (modo 8): el mismo boton en la Liga Master o en una copa abandonaria un partido que cuenta
        if (p.Modo != 8) throw new Aviso("Este partido no es un amistoso: no lo toco (salir lo daria por abandonado).");
        if (!Saltos()) throw new Aviso("La DLL instalada todavia no sabe salir del partido (falta la nueva).");
        bool codigo = PausaPorCodigo(); string porque = "";
        for (int i = 0; p.Nodo != "Match/MatchPause"; i++)
        {
            if (p.Nodo != "Match/MatchIdle") throw new Aviso("El partido esta en otra pantalla (" + p + "): volve al juego y pedilo de nuevo. No aprieto nada.");
            for (int k = 0; k < 50 && !p.Quieta; k++) { Obra.Dormir(100); p = P.Pantalla(); }
            if (p.Nodo != "Match/MatchIdle" || !p.Quieta) continue;
            if (i >= 5) throw new Aviso("Pedi la pausa 5 veces y no aparecio (pantalla: " + p + (porque == "" ? "" : "; " + porque) + "). Una cinematica puede no dejar pausar: proba en unos segundos.");
            if (codigo) { porque = Pausar(); if (porque != "") Obra.Dormir(1000); } else Apretar("START", p.Seq);
            for (var fin = DateTime.UtcNow.AddSeconds(4); DateTime.UtcNow < fin && (p = P.Pantalla()).Nodo != "Match/MatchPause"; ) Obra.Dormir(150);
            if (p.Escena != "partido") throw new Aviso("El partido se cerro mientras lo pausaba.");
        }
        string e = "";
        for (int i = 0; ; i++)
        {
            Obra.Dormir(600); var r = P.Json("/api/escena?salto=salir", ""); if (Mod.Num(r, "ok") != 0) break; e = Convert.ToString(r["error"]);
            if (i >= 6) throw new Aviso("El mod no pudo salir del partido: " + e);
        }
        Obra.Decir("Saliendo del partido");
        for (var fin = DateTime.UtcNow.AddSeconds(90); DateTime.UtcNow < fin; Obra.Dormir(300)) { p = P.Pantalla(); if (p.Nodo == "TopMenu/TopMenuNew" && p.Quieta) { Obra.Decir("Listo: el juego esta en el menu principal."); return; } }
        throw new Aviso("Sali del partido pero el menu principal no aparecio en 90 segundos (pantalla: " + p + ").");
    }
    void Trabado(Pantalla p, string motivo)
    {
        if (telonTexto != null) { TelonFuera(); Thread.Sleep(600); }   // la foto de como quedo tiene que mostrar el juego, no la pantalla de carga
        string f = Path.Combine(Dir, "trabado.jpg"); try { File.WriteAllBytes(f, P.Foto("trabado")); } catch (Exception) { f = "(no pude sacarla)"; }
        throw new Aviso("Pare en la pantalla \"" + p.Nodo + "\": " + motivo + ". Foto de como quedo: " + f);
    }

    public void Grabar(bool on) { P.Pedir("/api/mando?grabar=" + (on ? 1 : 0), ""); }
    // Lo anotado por el mod -> un camino. La pantalla en la que esta el juego al guardar es el FIN
    public string GuardarCamino(string nombre)
    {
        Grabar(false); string fin = P.Pantalla().Nodo; if (fin == "") throw new Aviso("El mod no sabe en que pantalla esta el juego.");
        var l = P.Texto("/api/mando").Split('\n').Select(x => x.TrimEnd('\r').Split('\t')).Where(x => x.Length == 4 && x[3] != "").ToList();
        while (l.Count > 0 && l[l.Count - 1][3] == fin) l.RemoveAt(l.Count - 1);   // lo apretado ya en la escena no hace falta para llegar
        if (l.Count == 0) throw new Aviso("No quedo ningun boton anotado antes de esta pantalla.");
        if (l.Any(x => (int.Parse(x[2]) & 15) != 0 && int.Parse(x[1]) > 400)) Obra.Decir("OJO: mantuviste apretada una flecha. Al repetirlo el menu puede avanzar distinta cantidad de renglones: conviene grabarlo de nuevo con toques cortos.");
        var o = new StringBuilder("; pantalla | boton | espera despues (ms). Grabado el " + DateTime.Now.ToString("dd/MM/yyyy HH:mm") + "\r\n");
        for (int i = 0; i < l.Count; i++)
        {
            int bits = int.Parse(l[i][2]), dura = int.Parse(l[i][1]), ms = i + 1 < l.Count && l[i + 1][3] == l[i][3] ? Math.Max(250, Math.Min(5000, int.Parse(l[i + 1][0]))) : 350;
            o.Append(l[i][3] + " | " + Nombre(bits) + (dura > 400 ? ":" + Math.Min(1500, dura) : "") + " | " + ms + "\r\n");
        }
        o.Append(fin + " | FIN\r\n");
        string f = Path.Combine(Path.Combine(Dir, "caminos"), Path.GetFileNameWithoutExtension(nombre) + ".txt"); Directory.CreateDirectory(Path.GetDirectoryName(f)); File.WriteAllText(f, o.ToString(), new UTF8Encoding(false));
        new Camino(f); return f;   // se relee: si no se entiende, que salte ahora
    }

    // ---------------------------------------------------------------- mientras se llega: sacar el cambio de flujo a tiempo, telon, partido directo
    DateTime vigT;
    void Vigilar(Pantalla x)
    {
        // el cambio de flujo se saca apenas el juego paso por el ultimo desvio, aunque esa pantalla haya durado un cuadro (el rastro del mod la trae)
        if (conFlujo != null && (flujoDestinos.Contains(x.Nodo) || x.Rastro.Any(r => r.Key > seqCarga && flujoDestinos.Contains(r.Value)))) SoltarFlujo();
        if ((DateTime.UtcNow - vigT).TotalMilliseconds < 500) return; vigT = DateTime.UtcNow;
        if (partido != null && !partidoPuesto) VigilarPartido();
        else if (partido != null && partido.Directo && !directoListo) VigilarDirecto();
        if (hayJuego) MirarCarga();
        if (telonTexto != null && (DateTime.UtcNow - telonT).TotalSeconds > 8) Telon(telonTexto);   // el telon vence solo: se renueva mientras se trabaja
    }

    // QUE ESTA HACIENDO EL JUEGO (01/01): la etapa de carga, las listas de carga, el estadio y los ms de placa por etapa del render, que el
    // juego sigue midiendo por dentro aunque Konami saco las pantallas que lo mostraban. Lo lee el mod (solo lectura); aca se cuenta
    static readonly string[] Horas = { "dia", "noche" }, Climas = { "sol", "lluvia", "nieve" };
    public static string CargaTxt(Dictionary<string, object> d)
    {
        var c = (Dictionary<string, object>)d["carga"]; int e = (int)Mod.Num(c, "etapa"), s = (int)Mod.Num(c, "sub"), p = (int)Mod.Num(c, "paso");
        if (Mod.Num(c, "hay") == 0 || e < 0) return "el juego todavia no armo su cargador de partidos";
        string otra = Mod.Num(c, "entrenamiento") > 0 ? "  (entrenamiento, paso " + (int)Mod.Num(c, "entrenamiento") + ")" : Mod.Num(c, "galeria") > 0 ? "  (galeria de repeticiones, paso " + (int)Mod.Num(c, "galeria") + ")" : Mod.Num(c, "tutorial") > 0 ? "  (tutorial, paso " + (int)Mod.Num(c, "tutorial") + ")" : "";
        if (e == 0) return "sin carga en marcha" + otra; if (e == 16) return "partido en juego" + otra;
        string n = Convert.ToString(c["nombre"]), pn = Convert.ToString(c["paso_nombre"]);
        return "CARGANDO, etapa " + e + "." + s + (n == "" ? "" : " " + n) + (p >= 0 && p != 0x1d && pn != "" ? "  /  escena del partido: " + pn : "") + otra;
    }
    public static string PlacaTxt(Dictionary<string, object> d, bool todo)
    {
        var g = (Dictionary<string, object>)d["gpu"]; double t = Mod.Num(g, "total"); var et = ((System.Collections.IList)g["etapas"]).Cast<System.Collections.IList>().ToList();
        if (t < 0 && et.Count == 0) return "";
        Func<double, string> ms = x => x.ToString("0.00", Mod.Inv);
        if (!todo) return (t >= 0 ? ms(t) + " ms de placa por cuadro" : "") + (et.Count == 0 ? "" : "  (" + string.Join(", ", et.Where(x => (int)Mod.Num(x[1]) <= 1 && Mod.Num(x[2]) >= 0.05 && Convert.ToString(x[0]) != "TOTAL").Take(6).Select(x => Convert.ToString(x[0]) + " " + ms(Mod.Num(x[2])))) + ")");
        return string.Join("\r\n", et.Select(x => "    " + new string(' ', 2 * Math.Min(6, (int)Mod.Num(x[1]))) + Convert.ToString(x[0]).PadRight(24) + (Mod.Num(x[2]) < 0 ? "?" : ms(Mod.Num(x[2])) + " ms")));
    }
    public string Informe()
    {
        var d = P.JuegoAhora(); if (d == null) throw new Aviso("La DLL instalada todavia no informa que esta haciendo el juego (falta la DLL nueva).");
        if (Mod.Num(d, "ok") == 0) throw new Aviso("El mod no puede leerlo: " + Convert.ToString(d["error"]));
        var o = new StringBuilder("Carga: " + CargaTxt(d) + "\r\n"); var e = (Dictionary<string, object>)d["estadio"];
        o.Append(Mod.Num(e, "hay") == 0 ? "Estadio: ninguno cargado\r\n" : "Estadio: " + (int)Mod.Num(e, "id") + ", " + Horas[Math.Max(0, Math.Min(1, (int)Mod.Num(e, "hora")))] + ", " + Climas[Math.Max(0, Math.Min(2, (int)Mod.Num(e, "clima")))] + (Mod.Num(e, "visible") != 0 ? ", a la vista" : ", creado pero oculto") + "\r\n");
        if (Mod.Num(d, "escena_menu") >= 0) o.Append("Escena de menu (reproductor de cinematicas): paso " + (int)Mod.Num(d, "escena_menu") + "\r\n");
        var ls = ((System.Collections.IList)d["listas"]).Cast<System.Collections.IList>().Where(x => Mod.Num(x[1]) > 0).ToList();
        o.Append("Listas de carga: " + (ls.Count == 0 ? "vacias" : string.Join(", ", ls.Select(x => Convert.ToString(x[0]) + " " + (int)Mod.Num(x[2]) + " de " + (int)Mod.Num(x[1])))) + "\r\n");
        // cuanto tardo cada lista en la ultima carga: desde el primer pedido hasta quedar completa. Primero las que mas tardaron
        var lt = ls.Where(x => x.Count >= 5 && Mod.Num(x[3]) >= 0 && Mod.Num(x[4]) >= Mod.Num(x[3])).OrderByDescending(x => Mod.Num(x[4]) - Mod.Num(x[3])).ToList();
        if (lt.Count > 0) o.Append("Lo que mas tardo en cargar: " + string.Join(", ", lt.Take(8).Select(x => Convert.ToString(x[0]) + " " + ((Mod.Num(x[4]) - Mod.Num(x[3])) / 1000).ToString("0.0", Mod.Inv) + " s")) + "\r\n");
        string pl = PlacaTxt(d, false); if (pl != "") o.Append("Placa: " + pl + "\r\n" + PlacaTxt(d, true) + "\r\n");
        var h = (System.Collections.IList)d["historia"];
        if (h.Count > 0) { o.Append("Ultima carga, paso a paso:\r\n"); foreach (System.Collections.IList x in h) o.Append("  " + (Mod.Num(x[0]) / 1000).ToString("0.00", Mod.Inv).PadLeft(6) + " s  " + x[1] + "\r\n"); o.Append(ResumenCarga(h) + "\r\n"); }
        return o.ToString().TrimEnd();
    }
    // cuanto duro cada etapa de la ultima carga (de la historia que lleva el mod)
    public static string ResumenCarga(System.Collections.IList h)
    {
        var et = new List<KeyValuePair<string, double>>(); string ult = null; double fin = 0;
        foreach (System.Collections.IList x in h)
        {
            string t = Convert.ToString(x[1]); fin = Mod.Num(x[0]) / 1000; if (!t.StartsWith("etapa ", StringComparison.Ordinal)) continue;
            int p = t.IndexOf('.'), q = t.IndexOf("  ", StringComparison.Ordinal); string num = p > 6 ? t.Substring(6, p - 6) : "?", nom = (q > 0 ? t.Substring(q + 2).Trim() : ""); if (nom == "") nom = "etapa " + num;
            if (num != ult) { et.Add(new KeyValuePair<string, double>(nom, fin)); ult = num; }
        }
        if (et.Count < 2) return "";
        var dur = new List<string>(); for (int i = 0; i + 1 < et.Count; i++) { double s = et[i + 1].Value - et[i].Value; if (s >= 0.05) dur.Add(et[i].Key + " " + s.ToString("0.0", Mod.Inv) + " s"); }
        return "  Etapas de la carga (" + (et[et.Count - 1].Value - et[0].Value).ToString("0.0", Mod.Inv) + " s en total): " + string.Join(", ", dur);
    }
    // mientras se lleva el juego a una escena: cuenta cada etapa cuando pasa y la pone en la pantalla de carga
    bool hayJuego; int histVisto, serieVista = -1; string telonBase;
    void EmpezarCarga()
    {
        hayJuego = false; histVisto = 0; serieVista = -1;
        try { var d = P.Vive() ? P.JuegoAhora() : null; if (d == null || Mod.Num(d, "ok") == 0) return; hayJuego = true; serieVista = (int)Mod.Num(d, "serie"); histVisto = ((System.Collections.IList)d["historia"]).Count; }
        catch (WebException) { } catch (IOException) { }
    }
    // El mod ya dice "partido" cuando la escena existe, pero el juego puede seguir cargando (estadio, hinchada, entrada). Con la pantalla de
    // carga puesta se espera a que termine de verdad, asi la foto no sale a medio cargar
    void EsperarCarga()
    {
        for (var t = DateTime.UtcNow; (DateTime.UtcNow - t).TotalSeconds < 120; Obra.Dormir(300))
        {
            Dictionary<string, object> d; try { d = P.JuegoAhora(); } catch (WebException) { return; } catch (IOException) { return; }
            if (d == null || Mod.Num(d, "ok") == 0) return; double e = Mod.Num((Dictionary<string, object>)d["carga"], "etapa"); if (e < 1 || e > 15) return; MirarCarga();
        }
        Obra.Decir("  aviso: el juego sigue cargando despues de 2 minutos; sigo igual (la orden \"juego\" dice en que etapa quedo).");
    }
    System.Collections.IList MirarCarga()
    {
        Dictionary<string, object> d; try { d = P.JuegoAhora(); } catch (WebException) { return null; } catch (IOException) { return null; }
        if (d == null || Mod.Num(d, "ok") == 0) { hayJuego = false; return null; }
        var h = (System.Collections.IList)d["historia"]; int serie = (int)Mod.Num(d, "serie"); if (serie != serieVista || h.Count < histVisto) { serieVista = serie; histVisto = 0; }
        for (; histVisto < h.Count; histVisto++)
        {
            var x = (System.Collections.IList)h[histVisto]; string t = Convert.ToString(x[1]); bool etapa = t.StartsWith("etapa ", StringComparison.Ordinal);
            if (t.StartsWith("escena del partido", StringComparison.Ordinal)) continue;   // los 22 jugadores, de a uno: quedan en la orden "juego"
            Obra.Decir("  carga " + (Mod.Num(x[0]) / 1000).ToString("0.0", Mod.Inv) + " s: " + t);
            int i = t.IndexOf("  ", StringComparison.Ordinal);
            if (etapa && telonTexto != null && telonBase != null && i > 0 && t.Length > i + 2) Telon(telonBase + ": " + t.Substring(i + 2).Trim().ToLowerInvariant());
        }
        return h;
    }

    // FRENAR LA CARGA POR ETAPAS (01/01). Agustin: "separar las etapas de cargas de estadios etc". {nombre, etapa, sub-paso, que se ve}
    public static readonly string[][] Frenos = {
        new[] { "equipos", "8", "-1", "antes de las camisetas y la escena del partido" }, new[] { "hinchada", "12", "-1", "antes de las animaciones de la hinchada" },
        new[] { "estadio", "11", "-1", "antes de cargar el estadio" }, new[] { "sonido", "13", "-1", "con el estadio ya cargado, antes del sonido" },
        new[] { "entrada", "14", "-1", "antes de la entrada a la cancha (ningun jugador creado)" }, new[] { "estadio_solo", "100", "-1", "el estadio a la vista con la cinematica de entrada, sin crear a los 22 jugadores" },
        new[] { "final", "15", "-1", "todo cargado, antes de empezar a jugar" } };
    Dictionary<string, object> PedirEtapas(string q) { NoOnline(); var d = P.Etapas(q); if (d == null) throw new Aviso("La DLL instalada todavia no frena la carga por etapas ni toca las partes del estadio (falta la DLL nueva)."); return d; }
    public string Frenar(string donde, int seg)
    {
        donde = donde.Trim().ToLowerInvariant(); if (donde == "no") { PedirEtapas("soltar=1"); return "Listo: la carga sigue sola."; }
        if (donde == "de_a_una" || donde == "todas") { PedirEtapas("paso=1&seg=" + seg); return "La proxima carga se frena en cada etapa. Con \"seguir\" pasa a la que sigue."; }
        var f = Frenos.FirstOrDefault(x => x[0] == donde); int n = 0;
        if (f == null && !(int.TryParse(donde, out n) && n >= 4 && n <= 15)) throw new Aviso("No se frenar en \"" + donde + "\". Hay: " + string.Join(", ", Frenos.Select(x => x[0])) + ", de_a_una, no.");
        PedirEtapas("frenar=" + (f == null ? n.ToString() : f[1]) + (f == null || f[2] == "-1" ? "" : "&sub=" + f[2]) + "&seg=" + seg);
        return "La proxima carga se frena " + (f == null ? "en la etapa " + n : "en \"" + donde + "\": " + f[3]) + ".";
    }
    public string SeguirCarga() { var d = PedirEtapas("seguir=1"); return Mod.Num(d, "de_a_una") > 0 ? "Sigue hasta la etapa que viene." : "La carga sigue sola."; }
    public string SoltarCarga() { var d = P.Etapas(); if (d == null || Convert.ToString(d["estado"]) == "nada" || Convert.ToString(d["estado"]) == "vencido") return ""; P.Etapas("soltar=1"); return "La carga que estaba frenada sigue sola."; }
    public static string EtapasTxt(Dictionary<string, object> d)
    {
        string est = Convert.ToString(d["estado"]), m = Convert.ToString(d["motivo"]); int don = (int)Mod.Num(d, "donde");
        if (Mod.Num(d, "frenada") > 0)
        {
            var f = Frenos.Where(x => x[1] == don.ToString() && (x[2] == "-1" || (int)Mod.Num(d, "donde_sub") >= int.Parse(x[2]))).LastOrDefault();
            return "CARGA FRENADA en la etapa " + (don == 100 ? "de los jugadores" : don + "." + (int)Mod.Num(d, "donde_sub")) + (f == null ? "" : ": " + f[3]) + ". Sigue sola en " + (int)Mod.Num(d, "quedan") + " s";
        }
        if (est == "esperando") return "Esperando una carga que pase por la etapa pedida"; if (est == "paso") return "De a una: esperando la etapa que viene";
        return m != "" ? m : "La carga no esta frenada";
    }
    // las partes del estadio: lista, o apagar / prender una
    public string Estadio(string parte, bool ver, int seg = 300)
    {
        var d = parte == null ? P.Etapas() : PedirEtapas("parte=" + Uri.EscapeDataString(parte.ToLowerInvariant()) + "&ver=" + (ver ? 1 : 0) + "&seg=" + seg); if (d == null) throw new Aviso("La DLL instalada todavia no toca las partes del estadio (falta la DLL nueva).");
        if (parte != null) return parte == "todas" ? "Estadio completo." : parte + (ver ? " a la vista." : " apagada (vuelve sola en " + seg + " s, o con \"estadio todas si\").");
        return string.Join("\r\n", Partes(d).Select(x => x.Key.PadRight(16) + (x.Hay ? x.Ver ? "a la vista  " : "APAGADA     " : "no cargada  ") + x.Que));
    }
    public class ParteEstadio { public string Key, Que; public bool Hay, Ver; }
    public static List<ParteEstadio> Partes(Dictionary<string, object> d) { return ((System.Collections.IList)d["partes"]).Cast<System.Collections.IList>().Select(x => new ParteEstadio { Key = Convert.ToString(x[0]), Que = Convert.ToString(x[1]), Hay = Mod.Num(x[2]) > 0, Ver = Mod.Num(x[3]) > 0 }).ToList(); }
    bool frenarPedido;   // esta escena pidio quedar frenada: llegar es que la carga este frenada, no que empiece el partido
    bool Frenada() { if (!frenarPedido) return false; try { var d = P.Etapas(); return d != null && Mod.Num(d, "frenada") > 0; } catch (WebException) { return false; } catch (IOException) { return false; } }

    // VISTAS PROPIAS (01/01). Agustin: "si no creamos esas vistas, vista de modelos, vistas de archivos, vistas de shadders, materiales etc".
    // Lo que el mod ya sabe contar del cuadro que el juego esta dibujando, puesto en ventanas que se leen, se filtran y se actualizan solas.
    public static readonly string[][] Vistas = {
        new[] { "dibujo", "Que se dibuja ahora: modelos y shaders de este cuadro" }, new[] { "pasadas", "Pasadas del motor (las etapas del render, en orden)" },
        new[] { "costo", "Costo por shader: ms de placa de los 40 mas caros (tarda unos segundos)" }, new[] { "registro", "Registro del mod (lo ultimo de PES21FX.log)" },
        new[] { "juego", "Que esta haciendo el juego: carga, estadio, listas y placa por etapa" } };
    // pruebaAbierta = quien llama ya tiene una prueba abierta en el mod (los cambios en vivo de la ventana): el medidor se prende dentro de esa
    public string Vista(string cual, bool pruebaAbierta = false)
    {
        switch (cual)
        {
            case "dibujo": return P.TextoMod("/api/inventario", "la lista de lo que se dibuja");
            case "pasadas": return P.TextoMod("/api/pasadas", "las pasadas del motor");
            case "juego": return Informe();
            case "registro":
            {
                string f = Path.Combine(P.CarpetaMod(), "PES21FX.log"); if (!File.Exists(f)) throw new Aviso("No encuentro el registro del mod: " + f);
                using (var s = new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                {
                    long desde = Math.Max(0, s.Length - 24000); s.Seek(desde, SeekOrigin.Begin); var b = new byte[s.Length - desde]; int n = s.Read(b, 0, b.Length);
                    string t = Encoding.GetEncoding(28591).GetString(b, 0, n); int i = desde > 0 ? t.IndexOf('\n') + 1 : 0; return t.Substring(i);
                }
            }
            case "costo":
            {
                // el medidor (x375) solo se prende dentro de una prueba: al terminar vuelve solo a como estaba
                NoOnline(); if (!pruebaAbierta && PruebaAbierta()) throw new Aviso("El mod tiene una prueba abierta de otro programa: espero a que termine.");
                P.Pedir("/api/prueba?on=1", "");
                try { P.Poner(new[] { new Fila { N = 375, C = 0, V = 1 } }); return P.TextoMod("/api/perfil", "el costo por shader", 70000); }
                finally { if (!pruebaAbierta) { try { P.Pedir("/api/prueba?on=0", ""); } catch (WebException) { } catch (IOException) { } } }
            }
            default: throw new Aviso("No conozco la vista \"" + cual + "\". Hay: " + string.Join(", ", Vistas.Select(x => x[0])));
        }
    }
    // RECARGAR EN VIVO: el mod vuelve a leer y compilar sus shaders (o tambien su configuracion) con el juego abierto.
    // Regla de la placa (30/12): nunca con el juego a menos de fps_minimo, y una cosa por vez
    public string Recargar(bool todo)
    {
        NoOnline(); var d0 = P.Datos(); Thread.Sleep(700); var d1 = P.Datos(); double f = (Mod.Num(d1, "cuadro") - Mod.Num(d0, "cuadro")) / Math.Max(1e-3, Mod.Num(d1, "hora") - Mod.Num(d0, "hora")), min = FpsMinimo();
        if (f < min) throw new Aviso("El juego va a " + f.ToString("0", Mod.Inv) + " cuadros por segundo (menos de " + min.ToString("0", Mod.Inv) + "): con la placa al tope no se recargan los shaders.");
        if (todo && PruebaAbierta()) throw new Aviso("Hay una prueba abierta en el mod (cambios en vivo o una lista): recargar la configuracion ahora pisaria lo que la prueba tiene que devolver. Cerrala primero.");
        P.Pedir(todo ? "/api/reload" : "/api/shaders", ""); Thread.Sleep(1500); var d = P.Datos();
        return (todo ? "Configuracion y shaders" : "Shaders") + " recargados. Shaders fallidos: " + Mod.Txt(d, "shaders_fallidos") + (d.ContainsKey("error_shader") && d["error_shader"] != "" ? "\r\nERROR DE SHADER: " + d["error_shader"] : "");
    }

    // TELON: la pantalla de carga del Estudio encima del juego (la dibuja el mod). Vence sola; aca se renueva y se saca al terminar
    string telonTexto; DateTime telonT;
    public bool Telon(string texto)
    {
        try
        {
            if (!P.Hay("/api/telon")) return false;
            if (Mod.Num(P.Json("/api/telon?on=1&seg=40&texto=" + Uri.EscapeDataString(texto), ""), "on") == 0) return false;   // el mod no la pone en los modos online
            telonTexto = texto; telonT = DateTime.UtcNow; return true;
        }
        catch (WebException) { return false; }
    }
    public void TelonFuera()
    {
        bool habia = telonTexto != null; telonTexto = null;
        try { if (P.Vive() && (habia || P.Hay("/api/telon"))) P.Pedir("/api/telon?on=0", ""); } catch (WebException) { }
    }

    // PARTIDO DIRECTO: el mod escribe modo, mandos y equipos cuando el juego llega (src/estudio_escena.cpp); Sider entrega dos pantallas cambiadas
    public class DatosPartido
    {
        public int Local, Visita, Lado = 1, Importancia = -1, Minutos, Estadio, Hora = -1, Clima = -1, Estacion = -1; public bool Nueva, Directo, Codigo;   // Nueva: la DLL elige el mando; Directo: sin crear la pantalla previa; Codigo: la DLL cambia las pantallas sin archivos
        public static DatosPartido Leer(string v)
        {
            var d = new DatosPartido(); var p = v.Split(new[] { ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries);
            const string forma = "Un partido se pide asi: partido = LOCAL VISITA [juega=local|visita|nadie] [minutos=1..60] [importancia=0..4]   (los equipos van por numero; \"EstudioCmd equipos\" los lista)";
            if (p.Length < 2 || !int.TryParse(p[0], out d.Local) || !int.TryParse(p[1], out d.Visita) || d.Local < 1 || d.Visita < 1 || d.Local > 262143 || d.Visita > 262143) throw new Aviso(forma);
            if (d.Local == d.Visita) throw new Aviso("Los dos equipos tienen que ser distintos (el mismo de los dos lados puede cerrar la pantalla previa al partido).");
            foreach (var x in p.Skip(2).Select(x => x.ToLowerInvariant()))
            {
                if (x == "juega=local") d.Lado = 1; else if (x == "juega=visita") d.Lado = 2; else if (x == "juega=nadie") d.Lado = 0;
                else if (x.StartsWith("minutos=", StringComparison.Ordinal) && int.TryParse(x.Substring(8), out d.Minutos) && d.Minutos >= 1 && d.Minutos <= 60) { }
                else if (x.StartsWith("importancia=", StringComparison.Ordinal) && int.TryParse(x.Substring(12), out d.Importancia) && d.Importancia >= 0 && d.Importancia <= 4) { }
                else throw new Aviso(forma + "  (no entiendo: " + x + ")");
            }
            return d;
        }
        public string Pedido(int seg) { return "/api/escena?local=" + Local + "&visita=" + Visita + "&mando=" + (Nueva ? -1 : 0) + "&lado=" + Lado + "&importancia=" + Importancia + "&seg=" + seg
            + (Directo ? "&directo=1&estadio=" + Estadio + "&hora=" + Hora + "&clima=" + Clima + "&estacion=" + Estacion + "&minutos=" + Minutos : ""); }
    }
    public static readonly string[] FlujoPartido = { "TopMenu/TopMenu.proceed+00_proceed_fade+return > Exhibition/ExhibiFlowInit", "Exhibition/ExhibiFlowInit.proceed > Exhibition/ExhibiChangeCompeDesignKind" };
    // (01/01) SIN LA PANTALLA PREVIA. Agustin: "el estudio deberia cargar directo en siertos parametros". El juego pasa de largo a MatchMenuEnd, que no dibuja
    // nada, y el mod deja ahi todo lo que la pantalla previa habria puesto. Los otros dos eventos no se usan en un amistoso: son las salidas del mod si algo
    // no se puede preparar (seguir por la pantalla previa, o volver al menu principal)
    public static readonly string[] FlujoDirecto = { "Exhibition/ExhibiChangeCompeDesignKind.proceed > MatchMenuSub/MatchMenuEnd",
        "MatchMenuSub/MatchMenuEnd.01_kickoff_MatchTrainingMatchMenu > Exhibition/ExhibiMatchMenu", "MatchMenuSub/MatchMenuEnd.03_kickoff_LobbyMatchMenu > Exhibition/ExhibiFlowEnd" };
    // (02/01) la DLL nueva cambia las pantallas ella misma, sin archivos ("desvio" en /api/escena: 1 puesto, 0 se pone con el pedido, -1 no pudo). Desde el menu
    // principal los archivos no alcanzaban: el juego ya tenia leido el TopMenu de fabrica y volvia al menu
    int Desvio() { var r = P.Json("/api/escena"); return r.ContainsKey("desvio") ? (int)Mod.Num(r, "desvio") : -1; }
    bool OriginalesDirecto() { string o = Path.Combine(Path.Combine(Dir, "flujo"), "originales"); return File.Exists(Path.Combine(Path.Combine(o, "Exhibition"), "ExhibiChangeCompeDesignKind.json")) && File.Exists(Path.Combine(Path.Combine(o, "MatchMenuSub"), "MatchMenuEnd.json")); }
    volatile DatosPartido partido; volatile bool partidoPuesto, directoListo; DateTime puestoT;
    void ArmarPartido(DatosPartido d)
    {
        d.Nueva = Saltos(); d.Codigo = false; d.Directo = d.Nueva && (Desvio() >= 0 || OriginalesDirecto()); bool dijo = false;
        for (var fin = DateTime.UtcNow.AddSeconds(150); ; )
        {
            var r = P.Json(d.Pedido(240), ""); if (Mod.Num(r, "ok") != 0) break; string e = Convert.ToString(r["error"]);
            if (d.Directo && e.StartsWith("directo:", StringComparison.Ordinal)) { d.Directo = false; continue; }   // la DLL no puede saltear la pantalla previa: por el camino de siempre
            // recien abierto el juego puede no estar dibujando todavia (Intro/MenuPreTitle): se reintenta, no se corta
            if (DateTime.UtcNow > fin || !(e.Contains("no esta dibujando") || e.Contains("todavia esta entrando"))) throw new Aviso("El mod no acepto el partido: " + e + (e.Contains("ya hay un partido") && P.Pantalla().Escena != "partido" ? "\r\nEs una falla de la DLL instalada: despues de un partido no deja cargar otro hasta cerrar y abrir el juego. La siguiente ya no la tiene." : ""));
            if (!dijo) { Obra.Decir("  el juego todavia no esta listo para recibir el partido: espero y vuelvo a probar"); dijo = true; } Obra.Dormir(1500);
        }
        d.Codigo = Desvio() == 1;   // recien ahora: el gancho se pone con el pedido
        if (d.Directo && !d.Codigo && !OriginalesDirecto()) { P.Pedir("/api/escena?soltar=1", ""); throw new Aviso("El mod no pudo poner el desvio por codigo (ver PES21FX.log) y faltan los originales en la carpeta flujo: no cargo nada."); }
        if (d.Codigo) Obra.Decir("  el mod lleva al juego al partido por codigo, sin cambiar archivos");
        if (d.Minutos > 0 && !d.Directo) Obra.Decir("  OJO: \"minutos\" solo anda sin la pantalla previa: queda lo que tenga elegido el juego");
        if (!d.Directo) Obra.Decir("  (este partido pasa por la pantalla previa del juego: " + (!d.Nueva ? "falta la DLL nueva" : !OriginalesDirecto() ? "faltan dos originales en la carpeta flujo" : "el mod no pudo ponerse en MatchMenuEnd") + ")");
        partido = d; partidoPuesto = directoListo = false; Obra.Decir("  el mod espera al juego para ponerle los equipos " + d.Local + " y " + d.Visita + (d.Lado == 0 ? " (OJO: juega la maquina de los dos lados; para jugar vos, juega=local)" : d.Lado == 1 ? " (vos con el local)" : " (vos con la visita)"));
    }
    // Como va el pedido en el mod. Si sigue esperando y le queda poco, se rearma ACA: el pedido al mod tiene que valer siempre mas que el
    // pedido a Sider (90 s), asi nunca queda el flujo cambiado sin el mod listo. Un rearme que el mod no acepta cuenta como "fallo".
    Dictionary<string, object> EstadoPartido(DatosPartido d, out string est)
    {
        var r = P.Json("/api/escena"); est = Convert.ToString(r["estado"]);
        if (est == "armado" && Mod.Num(r, "quedan") < 150)
        {
            var r2 = P.Json(d.Pedido(240), "");
            if (Mod.Num(r2, "ok") == 0) est = "fallo"; else { r = r2; est = Convert.ToString(r2["estado"]); }
        }
        return r;
    }
    void VigilarPartido()
    {
        string est; var r = EstadoPartido(partido, out est); string motivo = r.ContainsKey("motivo") ? Convert.ToString(r["motivo"]) : "";
        if (est == "puesto")
        {
            var h = (Dictionary<string, object>)r["puesto"]; partidoPuesto = true; puestoT = DateTime.UtcNow;
            Obra.Decir("  el mod puso el partido: local " + (int)Mod.Num(h, "local") + ", visita " + (int)Mod.Num(h, "visita") + (motivo == "" ? "" : "   OJO: " + motivo));
            if (!partido.Directo) SoltarFlujo();   // el juego ya paso las dos pantallas cambiadas (en el directo falta una: VigilarDirecto)
        }
        else if (est == "armado") { }
        else
        {
            if (est == "fallo") EsperarDesvio();
            SoltarFlujo(); throw new Aviso("El mod solto el partido antes de ponerlo (" + est + (motivo == "" ? "" : ": " + motivo) + ")." + (r.ContainsKey("directo") && Convert.ToString(r["directo"]) == "fallo" ? " El juego vuelve solo al menu principal." : ""));
        }
    }
    // Si el mod no pudo poner el partido, su salida (volver al menu) esta en el json de MatchMenuEnd, que el juego lee al ENTRAR a esa pantalla: con el juego ya
    // en camino hacia ahi no se puede sacar el cambio antes (con el json de fabrica esa salida carga un partido sin equipos). El mod espera 5 s ahi
    void EsperarDesvio()
    {
        if (conFlujo == null || partido == null || !partido.Directo) return;
        for (var fin = DateTime.UtcNow.AddSeconds(15); DateTime.UtcNow < fin; Thread.Sleep(150))
        {
            var r = P.Pantalla().Rastro.Where(x => x.Key > seqCarga).ToList(); int va = r.FindLastIndex(x => x.Value == "Exhibition/ExhibiFlowInit" || x.Value == "TopMenu/TopMenu");
            if (va < 0 || r.Skip(va).Any(x => x.Value == "MatchMenuSub/MatchMenuEnd" || x.Value == "TopMenu/TopMenuNew" || x.Value == "Exhibition/ExhibiMatchMenu")) return;
        }
    }
    void VigilarDirecto()
    {
        var r = P.Json("/api/escena"); string dr = Convert.ToString(r["directo"]), m = Convert.ToString(r["motivo"]); int paso = (int)Mod.Num(r, "directo_paso"), es = (int)Mod.Num(r, "estadio");
        if (dr == "espera" || dr == "preparado") return;
        directoListo = true; SoltarFlujo();
        if (dr == "hecho") Obra.Decir("  entra directo al partido, sin la pantalla previa" + (es > 0 && es < 1000 ? " (estadio " + es + ")" : ""));
        else if (dr == "previa") Obra.Decir("  no se pudo preparar sin la pantalla previa (paso " + paso + "): sigue por ella");
        else if (dr == "no" && Convert.ToString(r["estado"]) == "puesto") Obra.Decir("  el juego paso por su pantalla previa");
        else throw new Aviso("El mod no pudo armar el partido" + (m == "" ? "" : ": " + m) + ". El juego vuelve solo al menu principal.");
    }
    // sacado = el cambio de flujo ya no esta en el pedido a Sider. El mod se desarma DESPUES y con espera: Sider tarda hasta un segundo en ver
    // que el cambio se saco, y en ese rato el juego todavia puede entrar por las pantallas cambiadas (sin el mod esperando llegaria sin equipos).
    // Si el cambio no se pudo sacar, el mod NO se desarma: queda esperando y se suelta solo (dura mas que el pedido a Sider).
    void DesarmarPartido(bool sacado)
    {
        if (partido == null) return; bool puesto = partidoPuesto; partido = null; partidoPuesto = false;
        if (puesto) return;
        if (!sacado) { Obra.Decir("OJO: no pude sacar el cambio de flujo. El mod queda esperando y se suelta solo: asi el juego no puede llegar sin equipos."); return; }
        try { if (!P.Vive()) return; Thread.Sleep(2500); P.Pedir("/api/escena?soltar=1", ""); } catch (WebException) { } catch (IOException) { }
    }
    public string Equipos()
    {
        if (!P.Hay("/api/escena")) throw new Aviso("La DLL instalada todavia no trae el partido directo (falta la DLL nueva).");
        var r = P.Json("/api/escena?equipos=1"); if (Mod.Num(r, "ok") == 0) throw new Aviso("El juego todavia no cargo los equipos (" + Convert.ToString(r["error"]) + "). Proba desde el titulo o el menu principal.");
        var l = ((System.Collections.IEnumerable)r["equipos"]).Cast<object>().Select(x => ((System.Collections.IEnumerable)x).Cast<object>().Select(y => (int)Mod.Num(y)).ToArray()).ToList();
        return l.Count + " equipos (numero / estadio propio):\r\n" + string.Join("  ", l.Select(x => x[0] + "/" + x[1]));
    }

    // ---------------------------------------------------------------- una escena completa
    static readonly string[] ClavesEscena = { "titulo", "camino", "pausa", "camara", "partido", "telon", "frenar" };
    static readonly int[] SinLluvia = { 50, 63, 69, 70, 82, 84 };
    void RevisarLluvia(Pedido p, DatosPartido pd)   // con lluvia y el estadio del local: que ese estadio tenga luz de lluvia
    {
        if (p.Datos.Uno("clima") != "lluvia" || p.Datos.Uno("estadio") != "") return;
        var r = P.Json("/api/escena?equipos=1"); if (Mod.Num(r, "ok") == 0) return;
        foreach (var x in ((System.Collections.IEnumerable)r["equipos"]).Cast<object>().Select(x => ((System.Collections.IEnumerable)x).Cast<object>().Select(y => (int)Mod.Num(y)).ToArray()))
            if (x.Length > 1 && x[0] == pd.Local && Array.IndexOf(SinLluvia, x[1]) >= 0) throw new Aviso("El estadio del equipo " + pd.Local + " (" + x[1] + ") no tiene luz de lluvia: el juego puede quedarse cargando. Pedi otro clima, o otro estadio por numero.");
    }
    public Ini Escena(string nombre) { return Escena(new Ini(En("escenas", nombre)), nombre); }
    public Ini Escena(Ini e, string nombre)
    {
        var raras = e.Todo.Select(x => x.Key).Where(k => Array.IndexOf(Pedido.Claves, k) < 0 && Array.IndexOf(ClavesEscena, k) < 0).Distinct().ToList();
        if (raras.Count > 0) throw new Aviso("En la escena " + nombre + " no se que es: " + string.Join(", ", raras) + ". Se puede poner: " + string.Join(", ", ClavesEscena) + ", " + string.Join(", ", Pedido.Claves));
        var p = Pedido.De(e); Obra.Decir("Escena: " + e.Uno("titulo", nombre));
        string camino = e.Uno("camino"), tl = e.Uno("telon").ToLowerInvariant(); if (tl != "" && tl != "si" && tl != "no") throw new Aviso("telon tiene que ser: si o no");
        var pd = e.Uno("partido") == "" ? null : DatosPartido.Leer(e.Uno("partido"));
        if (pd != null)
        {
            if (p.Datos.Varios("flujo").Any()) throw new Aviso("Una escena con \"partido = ...\" no lleva \"flujo = ...\": el Estudio pone solo los dos cambios que hacen falta.");
            RevisarEstadio(p); Func<string, string[], int> cual = (k, o) => Array.IndexOf(o, p.Datos.Uno(k));   // -1 = no se pidio
            int.TryParse(p.Datos.Uno("estadio"), out pd.Estadio); pd.Hora = cual("hora", new[] { "dia", "noche" }); pd.Clima = cual("clima", new[] { "sol", "lluvia", "nieve" }); pd.Estacion = cual("estacion", new[] { "verano", "invierno" });
            if (camino == "") camino = "partido_directo";
            // sin luz de lluvia armada: el juego puede quedarse cargando (aviso del hilo de decompilacion, 31/12)
            int est; if (p.Datos.Uno("clima") == "lluvia" && int.TryParse(p.Datos.Uno("estadio"), out est) && Array.IndexOf(SinLluvia, est) >= 0) throw new Aviso("El estadio " + est + " no tiene luz de lluvia: el juego puede quedarse cargando. Pedi otro clima u otro estadio.");
        }
        if (p.Datos.Varios("flujo").Any() && camino == "") throw new Aviso("Una escena con cambio de flujo necesita su camino (camino = ...): sin el no se cuando sacar el cambio.");
        string frenar = e.Uno("frenar").Trim().ToLowerInvariant(); if (frenar != "" && pd == null) throw new Aviso("\"frenar = ...\" va en una escena con \"partido = ...\": es la carga de ese partido la que se frena.");
        if (frenar != "" && Frenos.All(x => x[0] != frenar)) throw new Aviso("frenar tiene que ser: " + string.Join(", ", Frenos.Select(x => x[0]))); bool quedoFrenada = false; frenarPedido = false;
        bool telon = tl == "" ? pd != null || p.Datos.Varios("flujo").Any() : tl == "si";   // por defecto, siempre que el juego pasa por pantallas que no hace falta ver
        try
        {
            if (pd != null)
            {
                // el juego tiene que estar abierto ANTES de cambiarle el flujo: primero el mod queda esperando y recien despues se cambian las pantallas
                // (con las pantallas cambiadas y sin el mod esperando, la pantalla previa al partido se abriria sin equipos y el juego se cierra)
                saltos = null; Abrir();
                if (!P.Hay("/api/escena")) throw new Aviso("La DLL instalada todavia no trae el partido directo (falta la DLL nueva).");
                var q = P.Pantalla(); if (q.Escena != "menu_o_editar") throw new Aviso("Ya hay " + (q.Escena == "repeticion" ? "una repeticion abierta" : "un partido cargado") + ": primero sali al menu principal (orden \"salir\") y pedi la escena de nuevo.");
                RevisarLluvia(p, pd);
                EmpezarCarga(); telonBase = "Cargando el partido"; if (telon) Telon(telonBase);
                if (frenar != "") { Obra.Decir("  " + Frenar(frenar, 600)); frenarPedido = true; }
                else { var fe = P.Etapas(); string est = fe == null ? "" : Convert.ToString(fe["estado"]); if (est == "esperando" || est == "paso") { frenarPedido = true; Obra.Decir("  (hay un freno de carga pedido: la escena termina cuando la carga quede frenada)"); } }
                ArmarPartido(pd); if (!pd.Codigo) foreach (var f in pd.Directo ? FlujoPartido.Concat(FlujoDirecto) : FlujoPartido) p.Agregar("flujo", f); Cargar(p, true);
            }
            else
            {
                if (!p.Vacio) Cargar(p, true);
                Abrir();
                EmpezarCarga(); telonBase = "Cargando la escena"; if (telon) Telon(telonBase);
            }
            if (camino != "") Ir(camino);
            // un partido que no puso el mod (ya habia una pantalla previa abierta a mano, por ejemplo) no se da por bueno
            if (pd != null && partido != null && !partidoPuesto) VigilarPartido();
            if (pd != null && !partidoPuesto) throw new Aviso("El juego llego a un partido, pero no es el que pidio el Estudio: el mod no llego a poner los equipos.");
            if (frenarPedido)
            {
                var fd = P.Etapas(); quedoFrenada = fd != null && Mod.Num(fd, "frenada") > 0;
                if (!quedoFrenada) throw new Aviso("El partido cargo sin frenarse donde se pidio" + (fd != null && Convert.ToString(fd["motivo"]) != "" ? " (" + Convert.ToString(fd["motivo"]) + ")" : "") + ".");
                Obra.Decir("  " + EtapasTxt(fd) + " (o con \"seguir\")."); if (hayJuego) MirarCarga();
            }
            else if (hayJuego) { EsperarCarga(); Obra.Dormir(300); var h = MirarCarga(); string r = h == null ? "" : ResumenCarga(h); if (r != "") Obra.Decir(r); }
        }
        finally { Obra.Limpiar(() => { bool sacado = false; if (frenarPedido && !quedoFrenada) { try { SoltarCarga(); } catch (Aviso) { } catch (WebException) { } catch (IOException) { } } frenarPedido = false; try { try { EsperarDesvio(); } catch (WebException) { } catch (IOException) { } SoltarFlujo(); sacado = true; } finally { try { DesarmarPartido(sacado); } finally { TelonFuera(); } } }); }
        if (!p.Vacio) ContarCargado(p);
        if (p.PideEscena && !quedoFrenada && !Coincide(p)) throw new Aviso("El mod NO ve la escena pedida: para el es " + Partido() + ". Si ya habia un partido abierto, sali al menu principal y pedila de nuevo.");
        return e;
    }
    Dictionary<string, object> Match() { return (Dictionary<string, object>)P.Json("/api/ping")["match"]; }
    public string Partido()
    {
        var m = Match(); if (Mod.Num(m, "known") == 0) return "un partido sin datos";
        int t = (int)Mod.Num(m, "timeofday"), w = (int)Mod.Num(m, "weather"), s = (int)Mod.Num(m, "season");
        return "estadio " + (int)Mod.Num(m, "stadium") + ", " + (t == 0 ? "dia" : "noche") + ", " + (w == 0 ? "sol" : w == 1 ? "lluvia" : "nieve") + ", " + (s == 0 ? "verano" : "invierno");
    }
    bool Coincide(Pedido p)
    {
        var c = p.Datos; string hay = ", " + Partido() + ",";
        return new[] { c.Uno("estadio") == "" ? "" : "estadio " + int.Parse(c.Uno("estadio")), c.Uno("hora"), c.Uno("clima"), c.Uno("estacion") }.All(x => x == "" || hay.Contains(", " + x + ","));
    }

    // ---------------------------------------------------------------- ventana del juego
    [StructLayout(LayoutKind.Sequential)] struct Ultimo { public uint cb, t; }
    [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref Ultimo u);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern bool BringWindowToTop(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] static extern bool AttachThreadInput(uint a, uint b, bool on);
    [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
    // Pone el juego adelante SOLO si nadie toco teclado ni mouse en los ultimos 15 segundos (nunca se le saca la ventana a quien esta escribiendo)
    bool TraerAdelante()
    {
        if (!Windows) return false;
        var p = Process.GetProcessesByName(proceso).FirstOrDefault(); IntPtr h = p == null ? IntPtr.Zero : p.MainWindowHandle; if (h == IntPtr.Zero) return false;
        IntPtr ad = GetForegroundWindow(); if (ad == h) return true;
        var u = new Ultimo { cb = 8 }; if (!GetLastInputInfo(ref u) || unchecked((uint)Environment.TickCount - u.t) < 15000) return false;
        uint pid, yo = GetCurrentThreadId(), otro = ad == IntPtr.Zero ? 0 : GetWindowThreadProcessId(ad, out pid);
        if (IsIconic(h)) ShowWindow(h, 9);
        if (otro != 0 && otro != yo) AttachThreadInput(yo, otro, true);
        SetForegroundWindow(h); BringWindowToTop(h);
        if (otro != 0 && otro != yo) AttachThreadInput(yo, otro, false);
        Thread.Sleep(600); bool ok = GetForegroundWindow() == h; Obra.Decir(ok ? "  (puse el juego adelante)" : "  (Windows no me dejo poner el juego adelante)"); return ok;
    }
}
