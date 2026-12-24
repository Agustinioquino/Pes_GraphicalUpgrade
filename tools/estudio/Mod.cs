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

class Pantalla
{
    public string Nodo = "", Escena = "", Campos = ""; public int Paso, Modo, Anotados; public uint Seq; public double Hace, QuietaHace; public bool Online, Gancho, Listo, Adelante;
    public bool Quieta { get { return Paso == 6; } }   // el juego termino de poner esta pantalla
    public bool Firme { get { return Quieta && Hace >= 0.8 && QuietaHace >= 0.8; } }   // y lleva un rato asi, con el mismo nombre: recien ahi se aprieta
    public override string ToString() { return (Nodo == "" ? "(sin nombre)" : Nodo) + (Quieta ? "" : " (cargando)") + ", " + Escena; }
}

class Mod   // el panel del mod: http://127.0.0.1:21021
{
    public static readonly CultureInfo Inv = CultureInfo.InvariantCulture;
    readonly string url;
    public Mod(int puerto) { url = "http://127.0.0.1:" + puerto; }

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
        return new Pantalla { Nodo = Convert.ToString(d["nodo"]), Escena = Convert.ToString(d["escena"]), Paso = (int)Num(d, "paso"), Modo = (int)Num(d, "modo"), Seq = (uint)Num(d, "seq"), Hace = Num(d, "hace"),
            QuietaHace = d.ContainsKey("quieta_hace") ? Num(d, "quieta_hace") : Num(d, "hace"), Campos = campos, Online = Num(d, "online") != 0, Gancho = Num(d, "gancho") != 0, Listo = Num(d, "listo") != 0, Adelante = Num(d, "adelante") != 0, Anotados = (int)Num(d, "anotados") };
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
        while (Num(Datos(), "cuadro") < fin) { if (DateTime.UtcNow > tope) throw new Aviso("El juego casi no avanza (ventana minimizada?)."); Thread.Sleep(40); }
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

    public void Poner(IEnumerable<Fila> fs)
    {
        var b = new StringBuilder(); foreach (var f in fs) b.AppendFormat(Inv, "{0} {1} {2:R}\n", f.N, f.C, f.V);
        if (b.Length == 0) return;
        var r = Json("/api/set", b.ToString()); if (Num(r, "bad") != 0) throw new Aviso("El mod no acepto " + (int)Num(r, "bad") + " de los valores pedidos (fila que no existe?).");
    }
    public Dictionary<int, float> Valores()   // lo que esta puesto ahora: fila * 4 + componente
    {
        var o = new Dictionary<int, float>(); var v = (System.Collections.IList)Json("/api/params")["live"];
        for (int i = 0; i < v.Count; i++) { var f = (System.Collections.IList)v[i]; for (int c = 0; c < 4; c++) o[i * 4 + c] = (float)Num(f[c]); }
        return o;
    }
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
