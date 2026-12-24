// Lista de pruebas: cambia valores del mod en el juego real, saca la foto, mide contra la foto "como esta" y arma el antes / despues.
// Todo lo que toca vuelve a su valor al terminar (y el mod lo devuelve solo a los 30 s si este programa se corta). Nunca guarda el ini.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;

class Prueba { public string Nombre, Camara; public List<Fila> Filas; }

class ListaPruebas
{
    public int Cuadros = 40; public double[] Zona; public string Camara = ""; public List<Fila> Siempre = new List<Fila>(); public readonly List<Prueba> Pruebas = new List<Prueba>();
    // nombre | camara | valores        siempre | camara | valores        cuadros | 40        zona | x y radio (partes de la imagen, 0 a 1)
    public ListaPruebas(string ruta)
    {
        int n = 0; var nombres = new HashSet<string>();
        foreach (var l in File.ReadAllLines(ruta, Encoding.UTF8))
        {
            n++; string s = l.Trim(); if (s == "" || s[0] == '#' || s[0] == ';') continue;
            var p = (s + "||").Split('|').Select(x => x.Trim()).ToArray(); string donde = Path.GetFileName(ruta) + ", renglon " + n + ": ";
            try
            {
                if (p[0] == "cuadros") { Cuadros = int.Parse(p[1]); if (Cuadros < 1 || Cuadros > 600) throw new Aviso("cuadros va de 1 a 600"); }
                else if (p[0] == "zona") { Zona = p[1].Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries).Select(x => double.Parse(x, Mod.Inv)).ToArray(); if (Zona.Length != 3 || Zona.Any(x => x <= 0 || x > 1)) throw new Aviso("zona va con 3 numeros entre 0 y 1: x y radio"); }
                else if (p[0] == "siempre") { Camara = p[1]; Siempre = Fila.Leer(p[2]); }
                else
                {
                    string nom = new string(p[0].Select(c => char.IsLetterOrDigit(c) && c < 128 || c == '-' ? c : '_').ToArray()); if (nom == "") throw new Aviso("falta el nombre"); if (nom.Length > 60) nom = nom.Substring(0, 60);
                    if (!nombres.Add(nom)) throw new Aviso("el nombre \"" + nom + "\" esta dos veces");
                    Pruebas.Add(new Prueba { Nombre = nom, Camara = p[1] == "" ? null : p[1], Filas = Fila.Leer(p[2]) });
                }
            }
            catch (FormatException) { throw new Aviso(donde + "hay un numero mal escrito"); }
            catch (Aviso a) { throw new Aviso(donde + a.Message); }
        }
        foreach (var q in Pruebas) if (q.Camara == null) q.Camara = Camara;
        if (Pruebas.Count == 0) throw new Aviso(Path.GetFileName(ruta) + ": no tiene ninguna prueba");
    }
}

class Foto : IDisposable   // una foto del juego, con sus numeros
{
    public readonly Bitmap Bmp; public readonly byte[] Px; public readonly int W, H, Paso;
    public Foto(byte[] jpg)
    {
        using (var m = new MemoryStream(jpg)) using (var b = new Bitmap(m)) { Bmp = new Bitmap(b.Width, b.Height, PixelFormat.Format24bppRgb); using (var g = Graphics.FromImage(Bmp)) g.DrawImage(b, 0, 0, b.Width, b.Height); }
        W = Bmp.Width; H = Bmp.Height; var d = Bmp.LockBits(new Rectangle(0, 0, W, H), ImageLockMode.ReadOnly, PixelFormat.Format24bppRgb);
        Paso = d.Stride; Px = new byte[Paso * H]; Marshal.Copy(d.Scan0, Px, 0, Px.Length); Bmp.UnlockBits(d);
    }
    public void Dispose() { Bmp.Dispose(); }
    // zona = x, y, radio en partes de la imagen (radio sobre el alto); null = toda
    public Rectangle Caja(double[] z)
    {
        if (z == null) return new Rectangle(0, 0, W, H);
        int r = Math.Max(4, (int)(z[2] * H)), x = (int)(z[0] * W), y = (int)(z[1] * H);
        return Rectangle.Intersect(new Rectangle(x - r, y - r, 2 * r, 2 * r), new Rectangle(0, 0, W, H));
    }
    // cuanto cambia contra otra foto: diferencia media por canal, de 0 a 255
    public double Dif(Foto o, Rectangle c)
    {
        if (o.W != W || o.H != H) throw new Aviso("Las fotos no tienen el mismo tamano (cambio la resolucion del juego en medio de la prueba).");
        long s = 0; for (int y = c.Top; y < c.Bottom; y++) { int i = y * Paso + c.Left * 3; for (int k = c.Width * 3; k > 0; k--, i++) s += Math.Abs(Px[i] - o.Px[i]); }
        return c.Width * c.Height == 0 ? 0 : s / (3.0 * c.Width * c.Height);
    }
    // brillo medio (0 a 255), cuanto varia y parte quemada (%)
    public double[] Luz(Rectangle c)
    {
        double s = 0, s2 = 0; long q = 0, n = (long)c.Width * c.Height; if (n == 0) return new double[3];
        for (int y = c.Top; y < c.Bottom; y++) { int i = y * Paso + c.Left * 3; for (int x = 0; x < c.Width; x++, i += 3) { double l = 0.114 * Px[i] + 0.587 * Px[i + 1] + 0.299 * Px[i + 2]; s += l; s2 += l * l; if (Px[i] > 250 && Px[i + 1] > 250 && Px[i + 2] > 250) q++; } }
        return new[] { s / n, Math.Sqrt(Math.Max(0, s2 / n - s / n * (s / n))), 100.0 * q / n };
    }
}

class Resultado { public string Nombre, Camara, Filas, Archivo, Base, Veredicto; public double Zona, Todo, Umbral, Luz, LuzBase, Quemado, Ms, MsBase, Fps; public double[] Caja; }

class Corrida
{
    readonly Juego j; readonly Mod P;
    public Corrida(Juego juego) { j = juego; P = juego.P; }

    double[] ponerCamara(string cam, Dictionary<int, float> antes)   // deja la camara pedida y devuelve la zona a medir (null = toda la imagen)
    {
        var p = cam.Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
        if (p.Length == 0)   // la que tenga el juego: si una camara anterior de esta lista prendio la libre, vuelve a como estaba
        { P.Poner(new[] { new Fila { N = 344, C = 0, V = antes[344 * 4] }, new Fila { N = 346, C = 0, V = antes[346 * 4] } }); P.Esperar(6); return null; }
        Func<int, double, double> n = (i, def) => p.Length > i ? double.Parse(p[i], Mod.Inv) : def;
        if (p[0] == "cara")   // cara giro altura media_altura_m subir_m [jugador]
        {
            double media = n(3, 0.16); string quien = string.Join(" ", p.Skip(5));
            P.Poner(new[] { new Fila { N = 344, C = 0, V = 1 }, new Fila { N = 346, C = 0, V = 1 } }); P.Esperar(6);   // camara libre pegada a la cara; al empezar a seguirla el angulo arranca de frente
            var r = P.Json("/api/cara?yaw=" + n(1, 0).ToString(Mod.Inv) + "&pitch=" + n(2, 0).ToString(Mod.Inv) + "&half=" + media.ToString(Mod.Inv) + "&lift=" + n(4, 0).ToString(Mod.Inv) + (quien == "" ? "" : "&jugador=" + Uri.EscapeDataString(quien)), "");
            if (Mod.Num(r, "ok") == 0) throw new Aviso("Camara: " + Convert.ToString(r["error"]) + (quien == "" ? "" : " (" + quien + ")"));
            return new[] { 0.5, 0.5, Math.Max(0.08, Math.Min(0.5, 0.5 * 0.12 / media)) };   // la cara queda en el centro; mide unos 12 cm de medio alto
        }
        if (p[0] == "libre" && p.Length >= 6)   // libre x y z giro altura
        {
            P.Poner(new[] { new Fila { N = 344, C = 0, V = 1 }, new Fila { N = 346, C = 0, V = 0 } }); P.Esperar(6);
            P.Pedir("/api/cam?x=" + p[1] + "&y=" + p[2] + "&z=" + p[3] + "&yaw=" + p[4] + "&pitch=" + p[5], ""); return null;
        }
        throw new Aviso("No entiendo la camara \"" + cam + "\". Va: cara giro altura media subir [jugador]   o   libre x y z giro altura   o nada");
    }

    Foto foto(string nombre, string dir, out string archivo)
    {
        var b = P.Foto(nombre); archivo = nombre + ".jpg"; File.WriteAllBytes(Path.Combine(dir, archivo), b); return new Foto(b);
    }
    static double ms(Dictionary<string, string> a, Dictionary<string, string> b)
    {
        double g = Mod.Num(b, "gpu_cuadros") - Mod.Num(a, "gpu_cuadros"); return g > 0 ? (Mod.Num(b, "gpu_total_ms") - Mod.Num(a, "gpu_total_ms")) / g : 0;
    }

    public string Correr(string lista, Ini escena, string salida = null)
    {
        var L = new ListaPruebas(j.En("pruebas", lista)); if (escena != null && L.Camara == "" && escena.Uno("camara") != "") foreach (var q in L.Pruebas) if (q.Camara == "") q.Camara = escena.Uno("camara");
        var d0 = P.Datos(); j.Cuidar(d0);
        string dir = salida ?? Path.Combine(Path.Combine(j.Dir, "resultados"), DateTime.Now.ToString("yyyyMMdd_HHmmss") + "_" + Path.GetFileNameWithoutExtension(lista)); Directory.CreateDirectory(dir);
        var grupos = L.Pruebas.GroupBy(x => x.Camara).ToList();
        Obra.Decir(L.Pruebas.Count + " pruebas en " + grupos.Count + " camara(s): unos " + (int)Math.Ceiling((L.Pruebas.Count + 3 * grupos.Count) * 3.5 * Math.Max(1, L.Cuadros / 40.0)) + " segundos. Escena: " + Mod.Txt(d0, "escena"));
        var antes = P.Valores(); var res = new List<Resultado>();
        var noHay = L.Pruebas.SelectMany(x => x.Filas).Concat(L.Siempre).Where(x => !antes.ContainsKey(x.N * 4 + x.C)).Select(x => x.ToString()).Distinct().ToList();
        if (noHay.Count > 0) throw new Aviso("El mod instalado no tiene estas filas (tiene " + antes.Count / 4 + "): " + string.Join(", ", noHay)); var avisos = new List<string>(); bool pausa = escena != null && escena.Uno("pausa") == "si";
        try
        {
            P.Pedir("/api/prueba?on=1", "");
            if (pausa) { P.Pedir("/api/pausa?on=1", ""); P.Esperar(90); }   // el visor de repeticiones tarda unos cuadros en frenar
            var siempre = new List<Fila> { new Fila { N = 375, C = 0, V = 1 } }; siempre.AddRange(L.Siempre);   // x375 = medidor de la placa
            int num = 0, g = 0;
            foreach (var grupo in grupos)
            {
                g++; P.Poner(siempre); double[] zona = ponerCamara(grupo.Key, antes); if (L.Zona != null) zona = L.Zona; P.Esperar(L.Cuadros);
                var fijo = P.Valores();   // asi queda todo "como esta" con esta camara: a esto vuelve cada prueba
                string fa, fb, fc; var da = P.Datos(); P.Esperar(20); var db = P.Datos(); double msBase = ms(da, db);
                using (var b1 = foto(string.Format("{0:00}_como_esta_camara{1}", num, g), dir, out fa))
                {
                    var caja = b1.Caja(zona); var lb = b1.Luz(caja);
                    if (lb[1] < 2) avisos.Add("Camara " + g + ": la foto base esta casi lisa en la zona medida (" + fa + "). Mirala antes de creer estos numeros.");
                    if (grupo.Key.StartsWith("cara", StringComparison.Ordinal) && db.ContainsKey("sigue_cara") && db["sigue_cara"] != "1") avisos.Add("Camara " + g + ": el mod dice que NO esta siguiendo la cara (la foto no esta encuadrada).");
                    P.Esperar(Math.Max(10, L.Cuadros / 2)); double ruido; using (var b2 = foto(string.Format("{0:00}_como_esta_repetida_camara{1}", num, g), dir, out fb)) ruido = b1.Dif(b2, caja);
                    var mios = new List<Resultado>();
                    foreach (var q in grupo)
                    {
                        num++; Obra.Decir(num + "/" + L.Pruebas.Count + " " + q.Nombre);
                        P.Poner(q.Filas); P.Esperar(L.Cuadros); var a = P.Datos(); P.Esperar(20); var b = P.Datos(); string f;
                        using (var ft = foto(string.Format("{0:00}_{1}", num, q.Nombre), dir, out f))
                        {
                            var l = ft.Luz(caja);
                            mios.Add(new Resultado { Nombre = q.Nombre, Camara = grupo.Key, Filas = string.Join(", ", q.Filas), Archivo = f, Base = fa, Zona = ft.Dif(b1, caja), Todo = ft.Dif(b1, new Rectangle(0, 0, ft.W, ft.H)),
                                Luz = l[0], LuzBase = lb[0], Quemado = l[2], Caja = new[] { caja.Left / (double)ft.W, caja.Top / (double)ft.H, caja.Right / (double)ft.W, caja.Bottom / (double)ft.H }, Ms = ms(a, b), MsBase = msBase, Fps = (Mod.Num(b, "cuadro") - Mod.Num(a, "cuadro")) / Math.Max(1e-3, Mod.Num(b, "hora") - Mod.Num(a, "hora")) });
                        }
                        // cada prueba parte de lo mismo: lo tocado vuelve al valor que tenia con esta camara
                        var vuelve = q.Filas.Select(x => new Fila { N = x.N, C = x.C, V = fijo[x.N * 4 + x.C] }).ToList(); P.Poner(vuelve);
                        if (q.Filas.Any(x => x.N == 620 && x.C == 3))   // la curva de color (w620) solo vuelve a prender si se mueve otro valor de esa fila (DLL del 24/12)
                        { float z = fijo[620 * 4 + 2]; P.Poner(new[] { new Fila { N = 620, C = 2, V = z + 0.001f } }); P.Esperar(2); P.Poner(new[] { new Fila { N = 620, C = 2, V = z } }); }
                        j.Cuidar(b);
                    }
                    P.Esperar(L.Cuadros); double corrida; using (var b3 = foto(string.Format("{0:00}_como_esta_al_final_camara{1}", num, g), dir, out fc)) corrida = b1.Dif(b3, caja);
                    double umbral = Math.Max(0.15, Math.Max(3 * ruido, corrida));
                    if (ruido > 1.0) avisos.Add(string.Format(Mod.Inv, "Camara {0}: la escena se mueve sola entre foto y foto (cambia {1:0.00} sin tocar nada): los cambios mas chicos que {2:0.00} no se distinguen. Conviene la repeticion en pausa.", g, ruido, umbral));
                    if (corrida > Math.Max(0.5, 5 * ruido)) avisos.Add(string.Format(Mod.Inv, "Camara {0}: al final la escena NO quedo igual que al principio (cambio {1:0.00}, el ruido es {2:0.00}): la escena se movio sola o algo quedo puesto. Compara {3} con {4}.", g, corrida, ruido, fa, fc));
                    foreach (var r in mios) { r.Umbral = umbral; r.Veredicto = r.Zona > umbral ? "ACTUA" : "no se nota"; res.Add(r); }
                }
            }
        }
        finally
        {
            // la curva de color (w620): si esta corrida la toco, al devolverla hay que mover otro valor de su fila para que vuelva a prender (DLL del 24/12)
            try
            {
                if (L.Pruebas.SelectMany(x => x.Filas).Concat(L.Siempre).Any(x => x.N == 620 && x.C == 3))
                { float z = antes[620 * 4 + 2]; P.Poner(new[] { new Fila { N = 620, C = 3, V = antes[620 * 4 + 3] }, new Fila { N = 620, C = 2, V = z + 0.001f } }); P.Esperar(2); P.Poner(new[] { new Fila { N = 620, C = 2, V = z } }); P.Esperar(2); }
            }
            catch (Exception) { }
            try { P.Pedir("/api/pausa?on=0", ""); } catch (Exception) { }
            try { P.Pedir("/api/prueba?on=0", ""); } catch (Exception) { }   // el mod devuelve todo lo tocado
        }
        // lo que esta corrida toco (valores de las pruebas, los de "siempre", la camara y el medidor) tiene que haber vuelto
        P.Esperar(3); var ahora = P.Valores(); var tocado = new HashSet<int>(L.Pruebas.SelectMany(x => x.Filas).Concat(L.Siempre).Select(x => x.N * 4 + x.C)) { 344 * 4, 346 * 4, 375 * 4 };
        var mal = tocado.Where(k => antes.ContainsKey(k) && Math.Abs(ahora[k] - antes[k]) > 1e-6).Select(k => new Fila { N = k / 4, C = k % 4, V = ahora[k] } + " (antes " + antes[k].ToString("0.####", Mod.Inv) + ")").ToList();
        avisos.Add(mal.Count == 0 ? "Todo volvio a como estaba antes de la prueba." : "OJO, estos valores NO volvieron: " + string.Join(", ", mal.Take(12)) + (mal.Count > 12 ? " y " + (mal.Count - 12) + " mas" : ""));
        Hojas.Escribir(dir, Path.GetFileNameWithoutExtension(lista), res, avisos, Mod.Txt(d0, "escena"));
        foreach (var a in avisos) Obra.Decir(a);
        Obra.Decir("Resultados: " + dir); return dir;
    }
}

static class Hojas   // lo que queda para mirar: resultados.txt, hoja_N.jpg (antes | despues) e index.html
{
    static string N(double v, string f = "0.00") { return v.ToString(f, Mod.Inv); }
    static string Linea(Resultado r)
    {
        return string.Format("{0}: {1}. Cambio en la zona {2} (se nota desde {3}), en toda la imagen {4}. Brillo de la zona {5} -> {6}. Quemado {7} %.{8}", r.Nombre, r.Veredicto, N(r.Zona), N(r.Umbral), N(r.Todo), N(r.LuzBase, "0"), N(r.Luz, "0"), N(r.Quemado, "0.0"),
            r.Ms > 0 ? string.Format(" Placa {0} -> {1} ms por cuadro ({2}{3}).", N(r.MsBase), N(r.Ms), r.Ms >= r.MsBase ? "+" : "", N(r.Ms - r.MsBase)) : "") + string.Format(" {0} cuadros por segundo.", N(r.Fps, "0"));
    }
    public static void Escribir(string dir, string titulo, List<Resultado> res, List<string> avisos, string escena)
    {
        var t = new StringBuilder("Estudio: " + titulo + "   " + DateTime.Now.ToString("dd/MM/yyyy HH:mm") + "   escena del juego: " + escena + "\r\n\r\n");
        foreach (var a in avisos) t.Append("* " + a + "\r\n");
        t.Append("\r\nCada foto se compara con \"como esta\" (misma camara, sin tocar nada). El cambio va de 0 a 255; por debajo de \"se nota desde\" es ruido de la imagen.\r\n\r\n");
        foreach (var r in res) t.Append(Linea(r) + "\r\n    valores: " + (r.Filas == "" ? "(ninguno)" : r.Filas) + (r.Camara == "" ? "" : "    camara: " + r.Camara) + "\r\n    fotos: " + r.Base + " | " + r.Archivo + "\r\n");
        File.WriteAllText(Path.Combine(dir, "resultados.txt"), t.ToString(), new UTF8Encoding(true));

        Func<string, string> h = System.Net.WebUtility.HtmlEncode;
        var w = new StringBuilder("<!doctype html><meta charset=utf-8><title>" + h(titulo) + "</title><style>body{background:#151515;color:#ddd;font:15px sans-serif;margin:18px}img{width:49%;cursor:pointer}h2{margin:26px 0 4px}.si{color:#7d6}.no{color:#999}p{margin:4px 0}</style>");
        w.Append("<h1>" + h(titulo) + "</h1><p>Escena del juego: " + h(escena) + ". Izquierda como esta, derecha con el cambio. Mantene apretada la foto de la derecha para ver el antes en el mismo lugar.</p>");
        foreach (var a in avisos) w.Append("<p>" + h(a) + "</p>");
        foreach (var r in res)
            w.Append("<h2 class=" + (r.Veredicto == "ACTUA" ? "si" : "no") + ">" + h(r.Nombre) + ": " + r.Veredicto + "</h2><p>" + h(Linea(r)) + "</p><p>" + h(r.Filas) + "</p><img src=\"" + r.Base + "\"><img src=\"" + r.Archivo + "\" onmousedown=\"this.src='" + r.Base + "'\" onmouseup=\"this.src='" + r.Archivo + "'\" onmouseleave=\"this.src='" + r.Archivo + "'\">");
        File.WriteAllText(Path.Combine(dir, "index.html"), w.ToString(), new UTF8Encoding(false));

        const int ancho = 640, tira = 24, porHoja = 8;
        for (int n = 0; n * porHoja < res.Count; n++)
        {
            var parte = res.Skip(n * porHoja).Take(porHoja).ToList(); int alto = 360;
            using (var p = Image.FromFile(Path.Combine(dir, parte[0].Base))) alto = Math.Max(1, ancho * p.Height / p.Width);
            using (var hoja = new Bitmap(ancho * 2, (alto + tira) * parte.Count, PixelFormat.Format24bppRgb)) using (var g = Graphics.FromImage(hoja)) using (var f = new Font(FontFamily.GenericSansSerif, 11f, GraphicsUnit.Pixel)) using (var lapiz = new Pen(Color.Yellow, 1f))
            {
                g.Clear(Color.Black); g.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
                for (int i = 0; i < parte.Count; i++)
                {
                    var r = parte[i]; int y = i * (alto + tira);
                    using (var a = Image.FromFile(Path.Combine(dir, r.Base))) g.DrawImage(a, 0, y + tira, ancho, alto);
                    using (var b = Image.FromFile(Path.Combine(dir, r.Archivo))) g.DrawImage(b, ancho, y + tira, ancho, alto);
                    if (r.Caja[2] - r.Caja[0] < 0.999) g.DrawRectangle(lapiz, (float)(ancho + r.Caja[0] * ancho), (float)(y + tira + r.Caja[1] * alto), (float)((r.Caja[2] - r.Caja[0]) * ancho), (float)((r.Caja[3] - r.Caja[1]) * alto));
                    g.DrawString("como esta", f, Brushes.Silver, 4, y + 5);
                    g.DrawString(r.Nombre + ": " + r.Veredicto + "   cambio " + N(r.Zona) + " (se nota desde " + N(r.Umbral) + ")   brillo " + N(r.LuzBase, "0") + " -> " + N(r.Luz, "0") + (r.Ms > 0 ? "   placa " + N(r.MsBase) + " -> " + N(r.Ms) + " ms" : ""), f, r.Veredicto == "ACTUA" ? Brushes.LightGreen : Brushes.Silver, ancho + 4, y + 5);
                }
                var q = new EncoderParameters(1); q.Param[0] = new EncoderParameter(System.Drawing.Imaging.Encoder.Quality, 90L);
                hoja.Save(Path.Combine(dir, "hoja_" + (n + 1) + ".jpg"), ImageCodecInfo.GetImageEncoders().First(x => x.FormatID == ImageFormat.Jpeg.Guid), q);
            }
        }
    }
}
