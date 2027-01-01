// Habla con el mod dentro del juego (src/panel.cpp y src/estudio.cpp) por http://127.0.0.1:21021. Solo esta PC.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;

class Aviso : Exception { public Aviso(string m) : base(m) { } }   // algo que hay que contarle a la persona, sin mas vueltas
class AvisoTiempo : Aviso { public AvisoTiempo(string m) : base(m) { } }   // no se pudo mover el tiempo de la repeticion (lo demas de la prueba puede seguir)

class Pantalla
{
    public List<KeyValuePair<uint, string>> Rastro = new List<KeyValuePair<uint, string>>();
    public string Nodo = "", Escena = "", Campos = ""; public int Paso, Modo, Anotados; public uint Seq; public double Hace, QuietaHace; public bool Online, Gancho, Listo, Adelante, Nueva;   // Nueva: la DLL lee bien el nombre y el paso (01/01)
    public bool Quieta { get { return Paso == 6; } }   // el juego termino de poner esta pantalla
    public bool Firme { get { return Quieta && Hace >= 0.8 && QuietaHace >= 0.8; } }   // y lleva un rato asi, con el mismo nombre: recien ahi se aprieta
    public bool SinLeer { get { return Gancho && Seq == 0; } }   // el gancho esta puesto pero el juego todavia no informo ninguna pantalla (pasa dentro del partido y de la repeticion)
    public override string ToString() { return (SinLeer ? "(el juego no informa la pantalla aca)" : (Nodo == "" ? "(sin nombre)" : Nodo) + (Quieta ? "" : " (cargando)")) + ", " + Escena; }
}

class Mod   // el panel del mod: http://127.0.0.1:21021
{
    public static readonly CultureInfo Inv = CultureInfo.InvariantCulture;
    readonly string url;
    public Mod(int puerto) { url = "http://127.0.0.1:" + puerto; ServicePointManager.UseNagleAlgorithm = false; }   // sin Nagle: los pedidos con cuerpo no esperan 200 ms

    public byte[] Pedir(string ruta, string cuerpo = null, int tope = 8000)
    {
        var r = (HttpWebRequest)WebRequest.Create(url + ruta);
        r.Proxy = null; r.Timeout = tope; r.ReadWriteTimeout = tope; r.KeepAlive = false; r.ServicePoint.Expect100Continue = false;
        if (cuerpo != null)
        {
            var b = Encoding.UTF8.GetBytes(cuerpo); r.Method = "POST"; r.ContentType = "text/plain"; r.ContentLength = b.Length;
            using (var s = r.GetRequestStream()) s.Write(b, 0, b.Length);
        }
        using (var a = r.GetResponse()) using (var s = a.GetResponseStream()) using (var m = new MemoryStream()) { s.CopyTo(m); return m.ToArray(); }
    }
    public string Texto(string ruta, string cuerpo = null, int tope = 8000) { return Encoding.UTF8.GetString(Pedir(ruta, cuerpo, tope)); }
    public Dictionary<string, object> Json(string ruta, string cuerpo = null, int tope = 8000)
    {
        return new JavaScriptSerializer { MaxJsonLength = 64 << 20 }.Deserialize<Dictionary<string, object>>(Texto(ruta, cuerpo, tope));
    }
    public static double Num(object o) { return Convert.ToDouble(o, Inv); }
    public static double Num(Dictionary<string, object> d, string k) { object o; return d.TryGetValue(k, out o) && o != null ? Num(o) : 0; }

    public bool Vive() { try { Pedir("/api/ping", null, 1500); return true; } catch (WebException) { return false; } catch (IOException) { return false; } }

    // la DLL de la tanda 1 sigue diciendo "partido" en los menus despues del primer partido (nadie borraba el ultimo tick): la pantalla manda
    public static string Placa(Dictionary<string, string> d) { return Num(d, "vram_tope_mb") > 0 ? Txt(d, "vram_mb") + " de " + Txt(d, "vram_tope_mb") + " MB" : "memoria sin medir (el medidor del mod, fila 375, esta apagado)"; }
    public static string Lugar(Dictionary<string, object> d)
    {
        string n = Convert.ToString(d["nodo"]), e = Convert.ToString(d["escena"]);
        return e == "partido" && (n.StartsWith("TopMenu/", StringComparison.Ordinal) || n.StartsWith("Intro/", StringComparison.Ordinal) || n.StartsWith("Exhibition/ExhibiFlow", StringComparison.Ordinal)) ? "menu_o_editar" : e;
    }
    public Pantalla Pantalla()
    {
        Dictionary<string, object> d;
        try { d = Json("/api/pantalla"); }
        catch (WebException e)
        {
            var r = e.Response as HttpWebResponse;
            if (r != null && r.StatusCode == HttpStatusCode.NotFound) throw new Aviso("El mod instalado en el juego todavia no trae la parte del Estudio (falta la DLL nueva).");
            throw;
        }
        object c; string campos = d.TryGetValue("campos", out c) && c is System.Collections.IEnumerable ? string.Join(" | ", ((System.Collections.IEnumerable)c).Cast<object>().Select(x => Convert.ToString(x))) : "";
        // (01/01) las ultimas pantallas por las que paso el juego, [seq, nombre]: las pantallas de paso duran un cuadro y mirando de a ratos no se ven
        var rastro = new List<KeyValuePair<uint, string>>(); object ra;
        if (d.TryGetValue("rastro", out ra) && ra is System.Collections.IEnumerable) foreach (var x in ((System.Collections.IEnumerable)ra).Cast<object>())
        { var par = (x as System.Collections.IEnumerable) == null || x is string ? null : ((System.Collections.IEnumerable)x).Cast<object>().ToArray(); if (par != null && par.Length == 2) rastro.Add(new KeyValuePair<uint, string>((uint)Num(par[0]), Convert.ToString(par[1]))); }
        return new Pantalla { Nodo = Convert.ToString(d["nodo"]), Escena = Lugar(d), Paso = (int)Num(d, "paso"), Modo = (int)Num(d, "modo"), Seq = (uint)Num(d, "seq"), Hace = Num(d, "hace"),
            QuietaHace = d.ContainsKey("quieta_hace") ? Num(d, "quieta_hace") : Num(d, "hace"), Campos = campos, Online = Num(d, "online") != 0, Gancho = Num(d, "gancho") != 0, Listo = Num(d, "listo") != 0, Adelante = Num(d, "adelante") != 0, Anotados = (int)Num(d, "anotados"), Nueva = d.ContainsKey("paso_crudo"), Rastro = rastro };
    }

    // los numeros del cuadro (clave=valor). "error_shader" puede venir varias veces: se juntan
    public Dictionary<string, string> Datos()
    {
        var d = new Dictionary<string, string>();
        byte[] b;
        try { b = Pedir("/api/datos"); }
        catch (WebException e)
        {
            var r = e.Response as HttpWebResponse; if (r != null && r.StatusCode == HttpStatusCode.InternalServerError) throw new Aviso("El juego esta abierto pero no esta dibujando (ventana minimizada?).");
            throw;
        }
        foreach (var l in Encoding.GetEncoding(1252).GetString(b).Split('\n'))
        {
            int i = l.IndexOf('='); if (i < 0) continue; string k = l.Substring(0, i), v = l.Substring(i + 1).Trim(), antes;
            d[k] = d.TryGetValue(k, out antes) ? antes + " // " + v : v;
        }
        return d;
    }
    public static double Num(Dictionary<string, string> d, string k) { string s; double v; return d.TryGetValue(k, out s) && double.TryParse(s, NumberStyles.Float, Inv, out v) ? v : 0; }
    public static string Txt(Dictionary<string, string> d, string k) { string s; return d.TryGetValue(k, out s) ? s : "?"; }

    // deja pasar n cuadros del juego: asi lo que se cambio ya llego a la imagen
    public void Esperar(int n)
    {
        double fin = Num(Datos(), "cuadro") + n; var tope = DateTime.UtcNow.AddSeconds(25);
        while (Num(Datos(), "cuadro") < fin) { Obra.Seguir(); if (DateTime.UtcNow > tope) throw new Aviso("El juego casi no avanza (ventana minimizada?)."); Thread.Sleep(40); }
    }

    static int s_foto; string carpetaMod;
    // La foto es la imagen del juego tal cual la dibuja (la saca el mod). Se trae y se borra de la carpeta del mod, para no llenarle el disco
    public byte[] Foto(string nombre)
    {
        string n = "estudio_" + DateTime.Now.ToString("HHmmssfff") + "_" + (++s_foto) + "_" + nombre;   // nombre nuevo cada vez: nunca se lee una foto vieja
        Pedir("/api/shot?name=" + n, "");
        for (int i = 0; i < 100; i++)
        {
            Thread.Sleep(80); byte[] j;
            try { j = Pedir("/capturas/" + n + ".jpg"); } catch (WebException) { continue; }
            if (j.Length < 100 || j[j.Length - 2] != 0xff || j[j.Length - 1] != 0xd9) continue;   // todavia la esta escribiendo
            try
            {
                if (carpetaMod == null) carpetaMod = Convert.ToString(Json("/api/ping")["dir"]);
                string f = Path.Combine(Path.Combine(Path.Combine(carpetaMod, "capturas"), "panel"), n + ".jpg"); if (File.Exists(f)) File.Delete(f);
            }
            catch (Exception) { }
            return j;
        }
        throw new Aviso("La foto no llego (" + nombre + ").");
    }

    // un pedido que el mod instalado puede no traer todavia: 404 = falta la DLL nueva, y se dice asi
    public Dictionary<string, object> Nuevo(string ruta, string pedido, string que)
    {
        try { return Json(ruta + (pedido == null ? "" : "?" + pedido), pedido == null ? null : ""); }
        catch (WebException e)
        {
            var r = e.Response as HttpWebResponse;
            bool t = ruta == "/api/tiempo";
            if (r != null && r.StatusCode == HttpStatusCode.NotFound) { string m = "El mod instalado en el juego no trae " + que + " (falta la DLL nueva)."; if (t) throw new AvisoTiempo(m); throw new Aviso(m); }
            if (r != null && (int)r.StatusCode == 409) { string m = "El mod no dejo usar " + que + " ahora (solo dentro de una prueba, y el tiempo ademas con la pausa puesta)."; if (t) throw new AvisoTiempo(m); throw new Aviso(m); }
            throw;
        }
    }
    public bool Hay(string ruta)   // el mod instalado contesta esa ruta?
    {
        try { Pedir(ruta, null, 3000); return true; }
        catch (WebException e) { var r = e.Response as HttpWebResponse; if (r == null) throw; return r.StatusCode != HttpStatusCode.NotFound; }
    }
    // la camara REAL de la repeticion (Baja / Alta, a quien mira, giro, zoom). Sin pedido la lee
    public Dictionary<string, object> Repcam(string pedido = null)
    {
        var r = Nuevo("/api/repcam", pedido, "la camara real de la repeticion");
        if (Num(r, "ok") == 0) throw new Aviso("Camara de la repeticion: " + (r.ContainsKey("error") ? Convert.ToString(r["error"]) : "no contesto") + ".");
        return r;
    }
    // el tiempo de la repeticion, en cuadros grabados. Solo se mueve en pausa y dentro de una prueba (estudio.cpp)
    public double TiempoPos()
    {
        var d = Nuevo("/api/tiempo", null, "el control del tiempo de la repeticion"); if (Num(d, "ok") == 0) throw new AvisoTiempo("No hay una repeticion abierta (o todavia no se movio desde que abrio el juego): el tiempo no se puede mover.");
        return Num(d, "pos");
    }
    public double TiempoA(string pedido)   // "mover=15" o "ir=1234.5": espera a que llegue y devuelve donde quedo
    {
        var d = Nuevo("/api/tiempo", pedido, "el control del tiempo de la repeticion");
        if (Num(d, "ok") == 0) throw new AvisoTiempo("Tiempo de la repeticion: " + (d.ContainsKey("error") ? Convert.ToString(d["error"]) : "no hay una repeticion abierta") + ".");
        var tope = DateTime.UtcNow.AddSeconds(28);   // el mod lo suelta solo a los 20 segundos
        for (;;)
        {
            Thread.Sleep(60); Obra.Seguir(); d = Nuevo("/api/tiempo", null, "el control del tiempo de la repeticion");
            if (Num(d, "yendo") == 0)
            {
                if ((int)Num(d, "llego") != 1) throw new AvisoTiempo("La repeticion no llego al momento pedido (para ese lado se termina la grabacion, o la pausa se solto).");
                return Num(d, "pos");
            }
            if (DateTime.UtcNow > tope) throw new AvisoTiempo("La repeticion no termina de moverse.");
        }
    }

    public void Poner(IEnumerable<Fila> fs)
    {
        var b = new StringBuilder(); foreach (var f in fs) b.AppendFormat(Inv, "{0} {1} {2:R}\n", f.N, f.C, f.V);
        if (b.Length == 0) return;
        var r = Json("/api/set", b.ToString()); if (Num(r, "bad") != 0) throw new Aviso("El mod no acepto " + (int)Num(r, "bad") + " de los valores pedidos (fila que no existe?).");
    }
    // Un texto del mod (inventario, pasadas, costo por shader). Los errores que el mod cuenta en el cuerpo (409, 500, 503) salen como aviso
    public string TextoMod(string ruta, string que, int tope = 8000)
    {
        Func<byte[], string> leer = b => { try { return Encoding.GetEncoding(1252).GetString(b); } catch (Exception) { return Encoding.GetEncoding(28591).GetString(b); } };
        try { return leer(Pedir(ruta, null, tope)); }
        catch (WebException e)
        {
            var r = e.Response as HttpWebResponse; if (r == null) throw;
            if (r.StatusCode == HttpStatusCode.NotFound) throw new Aviso("El mod instalado en el juego no trae " + que + " (falta una DLL mas nueva).");
            string cuerpo = ""; try { using (var s = new StreamReader(r.GetResponseStream(), Encoding.GetEncoding(28591))) cuerpo = s.ReadToEnd().Trim(); } catch (Exception) { }
            throw new Aviso("El mod no pudo dar " + que + (cuerpo == "" ? "" : ": " + cuerpo) + ".");
        }
    }
    public string CarpetaMod() { if (carpetaMod == null) carpetaMod = Convert.ToString(Json("/api/ping")["dir"]); return carpetaMod; }
    // que esta haciendo el juego (src/estudio_juego.cpp, solo lectura). null = la DLL instalada todavia no lo trae
    public Dictionary<string, object> JuegoAhora()
    {
        try { return Json("/api/juego"); }
        catch (WebException e) { var r = e.Response as HttpWebResponse; if (r != null && r.StatusCode == HttpStatusCode.NotFound) return null; throw; }
    }
    // frenar la carga por etapas y partes del estadio (src/estudio_etapas.cpp). null = la DLL instalada no lo trae
    public Dictionary<string, object> Etapas(string pedido = null)
    {
        try { var d = Json("/api/etapas" + (pedido == null ? "" : "?" + pedido), pedido == null ? null : ""); if (pedido != null && Num(d, "ok") == 0) throw new Aviso("El mod no lo hizo: " + Convert.ToString(d["error"]) + "."); return d; }
        catch (WebException e) { var r = e.Response as HttpWebResponse; if (r != null && r.StatusCode == HttpStatusCode.NotFound) return null; throw; }
    }
    // El menu del mod tal cual lo muestra Insert: tarjetas con su interruptor y sus perillas (fila, componente, rango u opciones).
    // Las perillas que no son filas (valores de tela, "ext") no se traen: esas solo se mueven desde el menu Insert.
    public List<Tarjeta> Menu()
    {
        var o = new List<Tarjeta>();
        foreach (Dictionary<string, object> g in (System.Collections.IList)Json("/api/menu")["groups"])
        {
            var t = (System.Collections.IList)g["t"];
            var k = new Tarjeta { Titulo = Convert.ToString(g["title"]), Seccion = Convert.ToString(g["section"]), Ayuda = Convert.ToString(g["desc"]), N = (int)Num(t[0]), C = (int)Num(t[1]) };
            if (k.C < 0 || k.C > 3) k.N = -1;
            foreach (Dictionary<string, object> x in (System.Collections.IList)g["sliders"])
            {
                var q = new Perilla { N = (int)Num(x["i"]), C = (int)Num(x["c"]), Etiqueta = Convert.ToString(x["label"]), Lo = Num(x["lo"]), Hi = Num(x["hi"]), Ayuda = Convert.ToString(x["help"]) };
                if (x.ContainsKey("ext") || q.N < 0 || q.C < 0 || q.C > 3) continue;
                if (x.ContainsKey("options"))
                {
                    q.Opciones = ((System.Collections.IList)x["options"]).Cast<object>().Select(Convert.ToString).ToArray(); q.Valores = ((System.Collections.IList)x["optVals"]).Cast<object>().Select(y => (float)Num(y)).ToArray();
                    if (q.Opciones.Length == 0 || q.Opciones.Length != q.Valores.Length) q.Opciones = null;
                }
                if (q.Opciones == null && !(q.Hi > q.Lo)) continue;   // sin rango no hay perilla que mover
                k.Perillas.Add(q);
            }
            o.Add(k);
        }
        return o;
    }
    public Dictionary<int, float> Valores()   // lo que esta puesto ahora: fila * 4 + componente
    {
        var o = new Dictionary<int, float>(); var v = (System.Collections.IList)Json("/api/params")["live"];
        for (int i = 0; i < v.Count; i++) { var f = (System.Collections.IList)v[i]; for (int c = 0; c < 4; c++) o[i * 4 + c] = (float)Num(f[c]); }
        return o;
    }
}

class Perilla { public int N, C; public string Etiqueta, Ayuda; public double Lo, Hi; public string[] Opciones; public float[] Valores; }
class Tarjeta   // una tarjeta del menu del mod: su interruptor (N < 0 = no tiene) y sus perillas
{
    public string Titulo, Seccion, Ayuda; public int N, C; public readonly List<Perilla> Perillas = new List<Perilla>();
    public override string ToString() { return (Seccion == "" ? "" : Seccion + " > ") + Titulo; }
    public bool Dice(string t) { return t == "" || ToString().IndexOf(t, StringComparison.OrdinalIgnoreCase) >= 0 || Perillas.Any(x => x.Etiqueta.IndexOf(t, StringComparison.OrdinalIgnoreCase) >= 0); }
}

struct Fila   // un valor del mod: "x640=0.5"
{
    public int N, C; public float V;
    public override string ToString() { return "xyzw"[C] + N.ToString() + "=" + V.ToString("0.####", Mod.Inv); }
    public static List<Fila> Leer(string t)
    {
        var o = new List<Fila>();
        foreach (var p in t.Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries))
        {
            var k = p.Split('='); string a = k[0].Trim(); int n; float v;
            if (k.Length != 2 || a.Length < 2 || "xyzw".IndexOf(a[0]) < 0 || !int.TryParse(a.Substring(1), out n) || !float.TryParse(k[1], NumberStyles.Float, Mod.Inv, out v))
                throw new Aviso("No entiendo el valor \"" + p.Trim() + "\" (va asi: x640=0.5)");
            o.Add(new Fila { N = n, C = "xyzw".IndexOf(a[0]), V = v });
        }
        return o;
    }
}
