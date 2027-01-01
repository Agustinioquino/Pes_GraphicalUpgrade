// Lista de pruebas: cambia valores del mod en el juego real, saca la foto, mide contra la foto "como esta" y arma el antes / despues.
// Todo lo que toca vuelve a su valor al terminar (y el mod lo devuelve solo a los 30 s si este programa se corta). Nunca guarda el ini.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

class Prueba { public string Nombre, Camara, SinShader; public bool Original; public List<Fila> Filas; }

class ListaPruebas
{
    public int Cuadros = 40; public double[] Zona; public string Camara = ""; public List<Fila> Siempre = new List<Fila>(); public readonly List<Prueba> Pruebas = new List<Prueba>();
    // pruebas en movimiento que se le hacen a cada prueba (y a "como esta"): parpadeo giro zoom tiempo corte
    public readonly HashSet<string> Mov = new HashSet<string>(); public double MovGiro = 8, MovZoom = 1.3, MovTiempo = 15;
    static readonly string[] Movs = { "parpadeo", "giro", "zoom", "tiempo", "corte" };

    // los valores de un renglon. Ademas de filas del mod: bypass=1 (la imagen original del juego) y sin_shader=HASH (apaga ese shader del mod)
    static List<Fila> valores(string t, Prueba q)
    {
        var resto = new List<string>();
        foreach (var x in t.Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries))
        {
            string v = x.Replace(" ", "").Replace("\t", "");
            if (v == "bypass=1") { if (q == null) throw new Aviso("bypass=1 no va en \"siempre\": va en una prueba"); q.Original = true; }
            else if (v.StartsWith("sin_shader=", StringComparison.Ordinal))
            {
                string h = v.Substring(11).ToLowerInvariant(); if (q == null) throw new Aviso("sin_shader no va en \"siempre\": va en una prueba");
                if (h.Length != 16 || h.Any(c => "0123456789abcdef".IndexOf(c) < 0) || h.All(c => c == '0')) throw new Aviso("sin_shader va con el numero ENTERO del shader (16 letras o numeros, como 619b86cb5691cdce)");
                if (q.SinShader != null) throw new Aviso("un solo sin_shader por prueba"); q.SinShader = h;
            }
            else resto.Add(x);
        }
        if (q != null && q.Original && q.SinShader != null) throw new Aviso("bypass=1 y sin_shader no van en la misma prueba (cuidado de la placa: una cosa por vez). Hacer dos pruebas.");
        return Fila.Leer(string.Join(",", resto));
    }

    // nombre | camara | valores     siempre | camara | valores     cuadros | 40     zona | x y radio (partes de la imagen, 0 a 1)
    // movimiento | parpadeo giro zoom tiempo corte (o: todo) | giro=8, zoom=1.3, tiempo=15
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
                else if (p[0] == "siempre") { Camara = p[1]; Siempre = valores(p[2], null); }
                else if (p[0] == "movimiento")
                {
                    foreach (var m in p[1].ToLowerInvariant().Split(new[] { ' ', ',' }, StringSplitOptions.RemoveEmptyEntries))
                    {
                        if (m == "todo") foreach (var x in Movs) Mov.Add(x);
                        else if (Array.IndexOf(Movs, m) >= 0) Mov.Add(m);
                        else throw new Aviso("no conozco \"" + m + "\". Va: parpadeo giro zoom tiempo corte, o todo");
                    }
                    if (Mov.Count == 0) throw new Aviso("falta que probar en movimiento: parpadeo giro zoom tiempo corte, o todo");
                    foreach (var kv in p[2].Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries))
                    {
                        var k = kv.Split('='); if (k.Length != 2) throw new Aviso("va asi: giro=8, zoom=1.3, tiempo=15"); double v = double.Parse(k[1].Trim(), Mod.Inv);
                        switch (k[0].Trim().ToLowerInvariant())
                        {
                            case "giro": if (v < 1 || v > 90) throw new Aviso("giro va de 1 a 90 grados"); MovGiro = v; break;
                            case "zoom": if (v < 1.05 || v > 3) throw new Aviso("zoom va de 1.05 a 3 (cuantas veces mas cerca)"); MovZoom = v; break;
                            case "tiempo": if (Math.Abs(v) < 1 || Math.Abs(v) > 100) throw new Aviso("tiempo va de 1 a 100 cuadros (negativo = para atras)"); MovTiempo = v; break;
                            default: throw new Aviso("va asi: giro=8, zoom=1.3, tiempo=15");
                        }
                    }
                }
                else
                {
                    string nom = new string(p[0].Select(c => char.IsLetterOrDigit(c) && c < 128 || c == '-' ? c : '_').ToArray()); if (nom == "") throw new Aviso("falta el nombre"); if (nom.Length > 60) nom = nom.Substring(0, 60);
                    if (!nombres.Add(nom)) throw new Aviso("el nombre \"" + nom + "\" esta dos veces");
                    var q = new Prueba { Nombre = nom, Camara = p[1] == "" ? null : p[1] }; q.Filas = valores(p[2], q); Pruebas.Add(q);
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

// ---------------------------------------------------------------- DIFERENCIA VISIBLE
// Cuanto se nota un cambio entre dos fotos, pensado como lo ve un ojo y no numero por numero: el color se pasa a Lab, se suaviza (el ojo
// resuelve menos el color que el brillo), se mide la distancia de color y se le da mas peso donde aparecen o desaparecen bordes.
// Es una version SIMPLIFICADA de la idea de FLIP (NVIDIA): no es FLIP. Da un mapa de 0 (igual) a 1 (muy distinto) por pixel.
static class Vista
{
    static readonly float[] lin = Enumerable.Range(0, 256).Select(i => { double c = i / 255.0; return (float)(c <= 0.04045 ? c / 12.92 : Math.Pow((c + 0.055) / 1.055, 2.4)); }).ToArray();
    static readonly float[] raiz = Enumerable.Range(0, 4097).Select(i => { double t = i / 4096.0; return (float)(t > 0.008856 ? Math.Pow(t, 1.0 / 3) : 7.787 * t + 16.0 / 116); }).ToArray();
    static float F(float t) { return raiz[t <= 0 ? 0 : t >= 1 ? 4096 : (int)(t * 4096 + 0.5f)]; }
    static float[][] Lab(Foto f)
    {
        int n = f.W * f.H; var L = new float[n]; var A = new float[n]; var B = new float[n];
        for (int y = 0; y < f.H; y++)
        {
            int i = y * f.Paso, o = y * f.W;
            for (int x = 0; x < f.W; x++, i += 3, o++)
            {
                float b = lin[f.Px[i]], g = lin[f.Px[i + 1]], r = lin[f.Px[i + 2]];
                float fx = F((0.4124f * r + 0.3576f * g + 0.1805f * b) / 0.9505f), fy = F(0.2126f * r + 0.7152f * g + 0.0722f * b), fz = F((0.0193f * r + 0.1192f * g + 0.9505f * b) / 1.089f);
                L[o] = 116 * fy - 16; A[o] = 500 * (fx - fy); B[o] = 200 * (fy - fz);
            }
        }
        return new[] { L, A, B };
    }
    static void Suavizar(float[] a, int w, int h, double sigma)
    {
        int r = (int)Math.Ceiling(sigma * 2.5); var k = new float[2 * r + 1]; float s = 0;
        for (int i = -r; i <= r; i++) s += k[i + r] = (float)Math.Exp(-i * i / (2 * sigma * sigma));
        for (int i = 0; i < k.Length; i++) k[i] /= s;
        var t = new float[a.Length];
        for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { float v = 0; for (int i = -r; i <= r; i++) { int xx = x + i; if (xx < 0) xx = 0; else if (xx >= w) xx = w - 1; v += a[y * w + xx] * k[i + r]; } t[y * w + x] = v; }
        for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { float v = 0; for (int i = -r; i <= r; i++) { int yy = y + i; if (yy < 0) yy = 0; else if (yy >= h) yy = h - 1; v += t[yy * w + x] * k[i + r]; } a[y * w + x] = v; }
    }
    static float[] Bordes(float[] L, int w, int h)
    {
        var e = new float[w * h];
        for (int y = 1; y < h - 1; y++) for (int x = 1; x < w - 1; x++)
        {
            int i = y * w + x; float gx = L[i + 1] - L[i - 1] + 0.5f * (L[i + 1 - w] - L[i - 1 - w] + L[i + 1 + w] - L[i - 1 + w]), gy = L[i + w] - L[i - w] + 0.5f * (L[i + w - 1] - L[i - w - 1] + L[i + w + 1] - L[i - w + 1]);
            e[i] = (float)Math.Sqrt(gx * gx + gy * gy);
        }
        return e;
    }
    public static float[] Mapa(Foto a, Foto b)
    {
        if (a.W != b.W || a.H != b.H) throw new Aviso("Las fotos no tienen el mismo tamano (" + a.W + "x" + a.H + " y " + b.W + "x" + b.H + ").");
        int w = a.W, h = a.H; var la = Lab(a); var lb = Lab(b);
        foreach (var q in new[] { la, lb }) { Suavizar(q[0], w, h, 1.0); Suavizar(q[1], w, h, 2.5); Suavizar(q[2], w, h, 2.5); }
        var ea = Bordes(la[0], w, h); var eb = Bordes(lb[0], w, h); var m = new float[w * h];
        for (int i = 0; i < m.Length; i++)
        {
            float dl = Math.Abs(la[0][i] - lb[0][i]), da = la[1][i] - lb[1][i], db = la[2][i] - lb[2][i];
            float c = Math.Min(1f, (dl + (float)Math.Sqrt(da * da + db * db)) / 40f), f = Math.Min(1f, Math.Abs(ea[i] - eb[i]) / 30f);
            m[i] = c <= 0 ? 0 : (float)Math.Pow(c, 1 - 0.5 * f);
        }
        return m;
    }
    public const int B = 32;   // lado del cuadradito con que se mira la imagen por zonas (se pisan de a medio cuadradito)
    // promedio del mapa (0 a 100) en cada cuadradito; nx, ny = cuantos hay a lo ancho y a lo alto (0 si la imagen es mas chica que uno)
    public static float[] Bloques(float[] m, int w, int h, out int nx, out int ny)
    {
        nx = w >= B ? (w - B) / (B / 2) + 1 : 0; ny = h >= B ? (h - B) / (B / 2) + 1 : 0; var o = new float[nx * ny];
        for (int by = 0; by < ny; by++) for (int bx = 0; bx < nx; bx++)
        {
            double t = 0; int x = bx * (B / 2), y = by * (B / 2);
            for (int yy = y; yy < y + B; yy++) { int i = yy * w + x; for (int k = 0; k < B; k++) t += m[i + k]; }
            o[by * nx + bx] = (float)(100 * t / (B * B));
        }
        return o;
    }
    // media (0 a 100) y parte de la imagen donde se nota (%)
    public static double[] Resumen(float[] m)
    {
        double s = 0; long notan = 0; for (int i = 0; i < m.Length; i++) { s += m[i]; if (m[i] > 0.1f) notan++; }
        return new[] { 100 * s / Math.Max(1, m.Length), 100.0 * notan / Math.Max(1, m.Length) };
    }
    // la foto de referencia en gris y oscura, con rojo donde cambio
    public static byte[] Calor(Foto a, float[] m)
    {
        using (var b = new Bitmap(a.W, a.H, PixelFormat.Format24bppRgb))
        {
            var d = b.LockBits(new Rectangle(0, 0, a.W, a.H), ImageLockMode.WriteOnly, PixelFormat.Format24bppRgb); var px = new byte[d.Stride * a.H];
            for (int y = 0; y < a.H; y++)
            {
                int i = y * a.Paso, o = y * d.Stride;
                for (int x = 0; x < a.W; x++, i += 3, o += 3)
                {
                    int g = (int)(0.4 * (0.114 * a.Px[i] + 0.587 * a.Px[i + 1] + 0.299 * a.Px[i + 2])); float v = Math.Min(1f, m[y * a.W + x] * 3);
                    px[o] = (byte)(g * (1 - v)); px[o + 1] = (byte)(g * (1 - v) + 90 * v * v); px[o + 2] = (byte)(g + (255 - g) * v);
                }
            }
            Marshal.Copy(px, 0, d.Scan0, px.Length); b.UnlockBits(d);
            using (var ms = new MemoryStream()) { b.Save(ms, ImageFormat.Jpeg); return ms.ToArray(); }
        }
    }
}

// La camara de un grupo de pruebas: ponerla, moverla un poco (pruebas en movimiento) y saber que zona de la imagen medir.
//   cara giro altura media_alto_m subir_m [jugador]     camara libre pegada a la cara (0 = de frente)
//   cuerpo giro altura media_alto_m subir_m [jugador]   igual, apuntando al medio del cuerpo: para pies y manos
//   libre x y z giro altura                             camara libre en un punto de la cancha
//   baja giro distancia_m [jugador]                     la camara Baja REAL de la repeticion (cuerpo, 3 a 7.5 m)
//   alta giro lente_mm [jugador]                        la camara Alta REAL de la repeticion (rostro, 40 a 600 mm)
//   (nada)                                              la que tenga el juego
class Camara
{
    readonly Mod P; readonly string[] p; public readonly string Tipo, Texto; readonly string quien; double giro0, zoom0;
    public double[] Zona;   // null = toda la imagen
    public bool Real { get { return Tipo == "baja" || Tipo == "alta"; } }
    public bool PuedeGirar { get { return Tipo != ""; } }
    public bool PuedeZoom { get { return Tipo != "" && Tipo != "libre"; } }

    public Camara(Mod mod, string texto)
    {
        P = mod; Texto = texto; p = texto.Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries); Tipo = p.Length == 0 ? "" : p[0].ToLowerInvariant();
        int fijos = Tipo == "cara" || Tipo == "cuerpo" ? 5 : Real ? 3 : Tipo == "libre" ? 6 : 0;
        if (Tipo != "" && fijos == 0 || Tipo == "libre" && p.Length != 6)
            throw new Aviso("No entiendo la camara \"" + texto + "\". Va: cara giro altura media subir [jugador]   cuerpo (igual)   libre x y z giro altura   baja giro distancia [jugador]   alta giro lente [jugador]   o nada");
        quien = Tipo == "libre" ? "" : string.Join(" ", p.Skip(fijos));
        for (int i = 1; i < Math.Min(p.Length, fijos); i++) { double v; if (!double.TryParse(p[i], NumberStyles.Float, Mod.Inv, out v)) throw new Aviso("Camara \"" + texto + "\": \"" + p[i] + "\" no es un numero"); }
    }
    double n(int i, double def) { return p.Length > i ? double.Parse(p[i], Mod.Inv) : def; }
    static string N(double v) { return v.ToString("0.####", Mod.Inv); }

    // tocada: se llama apenas se le pide al juego otra camara real (desde ahi hay que devolverla)
    public void Poner(Dictionary<int, float> antes, Action tocada = null)
    {
        Zona = null;
        if (Tipo == "") { P.Poner(new[] { new Fila { N = 344, C = 0, V = antes[344 * 4] }, new Fila { N = 346, C = 0, V = antes[346 * 4] } }); P.Esperar(6); return; }   // si otra camara de esta lista prendio la libre, vuelve a como estaba
        if (Tipo == "cara" || Tipo == "cuerpo")
        {
            P.Poner(new[] { new Fila { N = 344, C = 0, V = 1 }, new Fila { N = 346, C = 0, V = Tipo == "cuerpo" ? 3 : 1 } }); P.Esperar(6);   // camara libre pegada a la cara (o al medio del cuerpo); al empezar a seguir, el angulo arranca de frente
            Mover(0, 1); if (Tipo == "cara") { double media = n(3, 0.16); Zona = new[] { 0.5, 0.5, Math.Max(0.08, Math.Min(0.5, 0.5 * 0.12 / media)) }; }   // la cara queda en el centro; mide unos 12 cm de medio alto
            return;
        }
        if (Tipo == "libre") { P.Poner(new[] { new Fila { N = 344, C = 0, V = 1 }, new Fila { N = 346, C = 0, V = 0 } }); P.Esperar(6); Mover(0, 1); return; }
        // la camara real de la repeticion sobre el jugador elegido (el que tiene Agustin, o el del renglon), de frente + giro
        // primero se apaga la camara libre con /api/set: asi el mod anota como estaba y la devuelve al terminar (el cambio de camara real la apaga sin anotar)
        P.Poner(new[] { new Fila { N = 344, C = 0, V = 0 }, new Fila { N = 346, C = 0, V = 0 } }); P.Esperar(4);
        int modo = Tipo == "baja" ? 0 : 1; var r = P.Repcam();
        if (quien == "" && (int)Mod.Num(r, "objetivo") == 0) throw new Aviso("La camara de la repeticion esta en la pelota: elegi un jugador en el juego o pone su nombre al final de la camara (" + Texto + ").");
        if (tocada != null) tocada();
        int pedido = (int)Mod.Num(P.Repcam("modo=" + modo + (quien == "" ? "" : "&jugador=" + Uri.EscapeDataString(quien))), "objetivo");
        P.Esperar(8); r = P.Repcam();   // el juego arma la camara nueva en 1 o 2 cuadros
        if ((int)Mod.Num(r, "modo") != modo || (int)Mod.Num(r, "objetivo") != pedido || Mod.Num(r, "angulo_ok") == 0) throw new Aviso("La camara de la repeticion no quedo como se pidio (" + Texto + ").");
        double zoom = n(2, modo == 0 ? 4 : 130);
        P.Repcam("sumar=" + N((Mod.Num(r, "frente_ok") != 0 ? Mod.Num(r, "frente") : 0) + n(1, 0)) + "&zoom=" + N(zoom)); P.Esperar(4);
        r = P.Repcam(); if ((int)Mod.Num(r, "objetivo") != pedido) throw new Aviso("La camara de la repeticion cambio de jugador sola (" + Texto + ").");
        giro0 = Mod.Num(r, "giro"); zoom0 = Mod.Num(r, "zoom");
    }
    // giro = grados sumados a los de la lista; zoom = cuantas veces mas cerca (1 = como la lista). Mover(0, 1) = la camara de la lista
    public void Mover(double giro, double zoom)
    {
        if (Tipo == "cara" || Tipo == "cuerpo")
        {
            var r = P.Json("/api/cara?yaw=" + N(n(1, 0) + giro) + "&pitch=" + N(n(2, 0)) + "&half=" + N(n(3, 0.16) / zoom) + "&lift=" + N(n(4, 0)) + (quien == "" ? "" : "&jugador=" + Uri.EscapeDataString(quien)), "");
            if (Mod.Num(r, "ok") == 0) throw new Aviso("Camara: " + Convert.ToString(r.ContainsKey("error") ? r["error"] : "?") + (quien == "" ? "" : " (" + quien + ")"));
        }
        else if (Tipo == "libre") P.Pedir("/api/cam?x=" + p[1] + "&y=" + p[2] + "&z=" + p[3] + "&yaw=" + N(n(4, 0) + giro) + "&pitch=" + p[5], "");
        else if (Real) P.Repcam("giro=" + N(giro0 + giro) + "&zoom=" + N(Tipo == "baja" ? zoom0 / zoom : zoom0 * zoom));
    }
}

// Medidas en movimiento de una prueba (0 a 255, como las demas). NaN = no se midio.
class Mov
{
    public static readonly string[] Nombres = { "parpadeo quieto", "al girar la camara tarda", "al volver del giro queda distinto", "al acercar la camara tarda", "al volver de acercar queda distinto",
        "al mover el tiempo tarda", "al volver al mismo momento queda distinto", "despues de un corte de camara" };
    public static readonly string[] Fotos0 = { "parpadeo", "giro", "giro", "zoom", "zoom", "tiempo", "tiempo", "corte" };   // con que empiezan las fotos de cada medida
    public readonly double[] V = Enumerable.Repeat(double.NaN, 8).ToArray();
    public readonly List<KeyValuePair<string, byte[]>> Fotos = new List<KeyValuePair<string, byte[]>>();
    public bool Hay { get { return V.Any(x => !double.IsNaN(x)); } }
}

class Resultado { public string Nombre, Camara, Filas, Archivo, Base, Veredicto, MovTexto = ""; public double Zona, Todo, Umbral, Luz, LuzBase, Quemado, Ms, MsBase, Fps; public double[] Caja; public bool MovPeor; }

class Corrida
{
    readonly Juego j; readonly Mod P; Dictionary<string, object> suya; bool realTocada, realDicho, tiempoAnda = true, tiempoRoto; double tiempo0 = double.NaN;   // suya = la camara real de la repeticion que tenia puesta el
    public Corrida(Juego juego) { j = juego; P = juego.P; }
    static string N(double v, string f = "0.00") { return v.ToString(f, Mod.Inv); }

    Foto foto(string nombre, string dir, out string archivo)
    {
        var b = P.Foto(nombre); archivo = nombre + ".jpg"; File.WriteAllBytes(Path.Combine(dir, archivo), b); return new Foto(b);
    }
    static double ms(Dictionary<string, string> a, Dictionary<string, string> b)
    {
        double g = Mod.Num(b, "gpu_cuadros") - Mod.Num(a, "gpu_cuadros"); return g > 0 ? (Mod.Num(b, "gpu_total_ms") - Mod.Num(a, "gpu_total_ms")) / g : 0;
    }
    static double fps(Dictionary<string, string> a, Dictionary<string, string> b) { return (Mod.Num(b, "cuadro") - Mod.Num(a, "cuadro")) / Math.Max(1e-3, Mod.Num(b, "hora") - Mod.Num(a, "hora")); }

    // la camara de la repeticion, el jugador, el giro y la distancia que tenia el. Se llama DENTRO de la prueba y sin la pausa (en pausa el juego no la reacomoda)
    void devolverReal(List<string> avisos, bool ultima)
    {
        if (suya == null || !realTocada) return; var s = suya;
        try
        {
            P.Repcam("modo=" + (int)Mod.Num(s, "modo") + "&objetivo=" + (int)Mod.Num(s, "objetivo")); P.Esperar(8);
            if (Mod.Num(s, "angulo_ok") != 0) P.Repcam("giro=" + N(Mod.Num(s, "giro"), "0.####") + "&zoom=" + N(Mod.Num(s, "zoom"), "0.####"));
            realTocada = false;
        }
        catch (Exception e)
        {
            if (!(e is Aviso || e is WebException || e is IOException)) throw;
            if (ultima) avisos.Add("OJO: no pude devolver la camara de la repeticion a como estaba (" + e.Message + "). El mod devuelve solo el modo y el jugador; el giro y la distancia pueden haber quedado distintos.");
        }
    }

    // PRUEBA EN MOVIMIENTO (regla del proyecto: todo tiene que andar al cambiar de camara y al avanzar, pausar y retroceder el tiempo).
    // Con la escena en pausa mueve UNA cosa por vez, saca una foto apenas se movio y otra cuando la imagen se asento, la devuelve y repite:
    //   "tarda"          = cuanto sigue cambiando la imagen despues de que todo quedo quieto (estelas, sombras o luz que se acomodan tarde, cosas que aparecen de golpe)
    //   "queda distinto" = cuanto difiere de la foto de antes al volver EXACTO al mismo lugar / momento (lo que depende de lo que paso antes)
    // 'quieta' es la foto ya asentada de esta prueba. Al salir todo queda como estaba.
    Mov mover(ListaPruebas L, Camara cam, Foto quieta, Rectangle caja, string quien, List<string> avisos, double ruido)
    {
        var m = new Mov(); int C = L.Cuadros;
        Func<string, Foto> tomar = n => { var b = P.Foto(n); m.Fotos.Add(new KeyValuePair<string, byte[]>(n, b)); return new Foto(b); };
        Action<string> decir = t => { string a = quien + ": " + t; if (!avisos.Contains(a)) avisos.Add(a); };
        if (L.Mov.Contains("parpadeo"))
        {
            P.Esperar(6);
            using (var a = tomar("parpadeo_1")) { P.Esperar(6); using (var b = tomar("parpadeo_2")) m.V[0] = (quieta.Dif(a, caja) + a.Dif(b, caja)) / 2; }
        }
        // menos que esto: la imagen no cambio, o sea que lo que se quiso mover no se movio (3 veces lo que la imagen cambia sola)
        double piso = Math.Max(0.5, 3 * Math.Max(ruido, double.IsNaN(m.V[0]) ? 0 : m.V[0]));
        // En pausa el juego no reacomoda la camara REAL de la repeticion (medido el 30/12): con baja / alta no se prueban giro, zoom ni corte
        bool mueve = !cam.Real;
        if (!mueve && !realDicho && (L.Mov.Contains("giro") || L.Mov.Contains("zoom") || L.Mov.Contains("corte")))
        { realDicho = true; avisos.Add("Con la camara real de la repeticion (baja / alta) no se prueban giro, zoom ni corte: en pausa el juego no la mueve. Para esas tres usar cara o cuerpo. Parpadeo y tiempo si se prueban."); }
        // ida y vuelta de UNA cosa: en k va "tarda" y en k + 1 "queda distinto". La vuelta se hace siempre, aunque se corte o se pare en el medio
        Action<int, string, string, Action, Action> idaVuelta = (k, que, como, ir, volver) =>
        {
            bool vale = true; double minimo = que == "tiempo" ? Math.Max(0.15, piso * 0.3) : piso;   // unos cuadros de repeticion cambian menos imagen que mover la camara
            try
            {
                ir(); P.Esperar(2);
                using (var a1 = tomar(que + "_1_recien"))
                {
                    P.Esperar(C);
                    using (var a2 = tomar(que + "_2_asentado"))
                    {
                        if (quieta.Dif(a2, caja) >= minimo) m.V[k] = a1.Dif(a2, caja);
                        else { vale = false; decir("al " + como + " la imagen no cambio: esa medida no vale"); }
                    }
                }
            }
            finally { Obra.Limpiar(volver); }
            P.Esperar(2);
            using (var b1 = tomar(que + "_3_vuelta_recien"))
            {
                P.Esperar(C);
                using (var b2 = tomar(que + "_4_vuelta_asentado")) if (vale) { m.V[k] = Math.Max(m.V[k], b1.Dif(b2, caja)); m.V[k + 1] = quieta.Dif(b2, caja); }
            }
        };
        if (mueve && L.Mov.Contains("giro") && cam.PuedeGirar) { idaVuelta(1, "giro", "girar la camara", () => cam.Mover(L.MovGiro, 1), () => cam.Mover(0, 1)); j.Cuidar(P.Datos()); }
        if (mueve && L.Mov.Contains("zoom") && cam.PuedeZoom) { idaVuelta(3, "zoom", "acercar la camara", () => cam.Mover(0, L.MovZoom), () => cam.Mover(0, 1)); j.Cuidar(P.Datos()); }
        if (L.Mov.Contains("tiempo") && tiempoAnda)
        {
            bool movido = false;   // siempre se vuelve al MISMO momento (el de la primera vez en esta corrida): asi el error de cada vuelta no se suma
            try
            {
                idaVuelta(5, "tiempo", "mover el tiempo", () => { if (double.IsNaN(tiempo0)) tiempo0 = P.TiempoPos(); movido = true; P.TiempoA("mover=" + N(L.MovTiempo, "0.####")); },
                    () => { if (!movido) return; try { P.TiempoA("ir=" + N(tiempo0, "0.####")); } catch (AvisoTiempo) { tiempoRoto = true; throw; } });
            }
            catch (AvisoTiempo e)   // solo lo del tiempo: una parada, la placa llena o el juego que no contesta siguen de largo y cortan la corrida
            {
                if (tiempoRoto) throw new Aviso("No pude volver al mismo momento de la repeticion (" + e.Message + "): paro aca, las fotos que siguen ya no se podrian comparar.");
                if (e.Message.Contains("no esta en pausa")) throw new Aviso("La repeticion dejo de estar en pausa en medio de la prueba (un boton del mando?): paro aca, lo que sigue ya no se podria comparar.");
                tiempoAnda = false; m.V[5] = m.V[6] = double.NaN;
                avisos.Add("Tiempo: " + e.Message + " En esta corrida no se prueba avanzar / retroceder" + (!e.Message.Contains("no llego") ? "." : L.MovTiempo > 0 ? " (si la repeticion esta al final, probar tiempo=-15)." : " (si la repeticion esta al principio, probar tiempo=15)."));
            }
            j.Cuidar(P.Datos());
        }
        if (mueve && L.Mov.Contains("corte") && cam.PuedeGirar)
        {
            bool vale = false;
            try { cam.Mover(120, 1); P.Esperar(6); using (var lejos = tomar("corte_0_otro_lado")) vale = quieta.Dif(lejos, caja) >= piso; }
            finally { Obra.Limpiar(() => cam.Mover(0, 1)); }
            P.Esperar(2);
            using (var c = tomar("corte_1_recien")) { if (vale) m.V[7] = quieta.Dif(c, caja); else decir("al cortar la camara la imagen no cambio: esa medida no vale"); }
            P.Esperar(C); j.Cuidar(P.Datos());
        }
        return m;
    }
    // unos segundos por prueba que lleva lo de arriba
    static int segundosMov(ListaPruebas L, Camara cam, double cuadrosPorSeg)
    {
        bool mueve = !cam.Real;
        int idas = (mueve && L.Mov.Contains("giro") && cam.PuedeGirar ? 1 : 0) + (mueve && L.Mov.Contains("zoom") && cam.PuedeZoom ? 1 : 0) + (L.Mov.Contains("tiempo") ? 1 : 0), corte = mueve && L.Mov.Contains("corte") && cam.PuedeGirar ? 1 : 0;
        double f = Math.Max(1, cuadrosPorSeg); return (int)Math.Ceiling(((idas * 2 + corte) * (L.Cuadros + 4) + 20) / f + (idas * 4 + corte * 2 + 2) * 0.5);
    }
    // compara lo medido en movimiento con lo de "como esta" (misma camara). Devuelve que medidas empeoraron
    static List<int> juzgar(Resultado r, Mov m, Mov b, double ruido)
    {
        var peor = new List<int>(); var mejor = new List<int>(); var t = new List<string>(); double margen = Math.Max(0.3, 2 * ruido); int comparadas = 0;
        for (int i = 0; i < m.V.Length; i++)
        {
            if (double.IsNaN(m.V[i])) continue; bool hay = b != null && !double.IsNaN(b.V[i]); if (hay) comparadas++;
            t.Add(Mov.Nombres[i] + " " + N(m.V[i]) + (hay ? " (como esta " + N(b.V[i]) + ")" : " (como esta: sin medir)"));
            if (hay && m.V[i] > b.V[i] * 1.5 + margen) peor.Add(i); else if (hay && m.V[i] < b.V[i] / 1.5 - margen) mejor.Add(i);
        }
        r.MovPeor = peor.Count > 0;
        if (t.Count > 0) r.MovTexto = "En movimiento: " + (peor.Count > 0 ? "EMPEORA (" + string.Join("; ", peor.Select(i => Mov.Nombres[i])) + "). " : mejor.Count > 0 ? "mejora (" + string.Join("; ", mejor.Select(i => Mov.Nombres[i])) + "). " : comparadas == 0 ? "sin con que comparar. " : "igual que como esta. ") + string.Join(", ", t) + ".";
        return peor;
    }
    static void guardarMov(string dir, string pref, Mov m, List<int> cuales)   // cuales = null: todas las fotos; si no, solo las de esas medidas
    {
        var q = m.Fotos.Where(f => cuales == null || cuales.Any(i => f.Key.StartsWith(Mov.Fotos0[i], StringComparison.Ordinal))).ToList();
        if (q.Count > 0) { string d = Path.Combine(dir, "mov"); Directory.CreateDirectory(d); foreach (var f in q) File.WriteAllBytes(Path.Combine(d, pref + "_" + f.Key + ".jpg"), f.Value); }
        m.Fotos.Clear();
    }

    public string Correr(string lista, Ini escena, string salida = null)
    {
        var L = new ListaPruebas(j.En("pruebas", lista)); if (escena != null && L.Camara == "" && escena.Uno("camara") != "") foreach (var q in L.Pruebas) if (q.Camara == "") q.Camara = escena.Uno("camara");
        var camaras = L.Pruebas.Select(x => x.Camara).Distinct().ToDictionary(x => x, x => new Camara(P, x));   // se leen todas antes de tocar nada: una camara mal escrita no corta la corrida por la mitad
        j.NoOnline();
        var d0 = P.Datos(); j.Cuidar(d0);
        if (Mod.Num(P.Json("/api/ping"), "bypass") != 0) throw new Aviso("El mod esta mostrando la imagen original del juego (bypass): asi ninguna prueba cambia nada. Apagalo y volve a correr la lista.");
        if (camaras.Values.Any(c => c.Real)) suya = P.Repcam();   // antes de tocar nada: la camara de la repeticion que tiene puesta el (y si no hay repeticion abierta, lo dice aca)
        string dir = salida ?? Path.Combine(Path.Combine(j.Dir, "resultados"), DateTime.Now.ToString("yyyyMMdd_HHmmss") + "_" + Path.GetFileNameWithoutExtension(lista)); Directory.CreateDirectory(dir);
        var grupos = L.Pruebas.GroupBy(x => x.Camara).ToList();
        Obra.Decir(L.Pruebas.Count + " pruebas en " + grupos.Count + " camara(s): unos " + (int)Math.Ceiling((L.Pruebas.Count + 3 * grupos.Count) * 3.5 * Math.Max(1, L.Cuadros / 40.0)) + " segundos" + (L.Mov.Count > 0 ? ", mas las pruebas en movimiento" : "") + ". Escena: " + Mod.Txt(d0, "escena"));
        var antes = P.Valores(); var res = new List<Resultado>();
        var noHay = L.Pruebas.SelectMany(x => x.Filas).Concat(L.Siempre).Where(x => !antes.ContainsKey(x.N * 4 + x.C)).Select(x => x.ToString()).Distinct().ToList();
        if (noHay.Count > 0) throw new Aviso("El mod instalado no tiene estas filas (tiene " + antes.Count / 4 + "): " + string.Join(", ", noHay));
        var avisos = new List<string>(); bool pausa = escena != null && escena.Uno("pausa") == "si", bypassMio = false;
        double fpsMin = j.FpsMinimo();
        if (L.Mov.Count > 0 && !pausa) { L.Mov.Clear(); avisos.Add("Las pruebas en movimiento necesitan la escena en pausa (una escena con pausa = si): en esta corrida no se hicieron."); }
        try
        {
            P.Pedir("/api/prueba?on=1", "");
            if (pausa)
            {
                var rp = P.Nuevo("/api/pausa", "on=1", "la pausa de la repeticion");
                if (Mod.Num(rp, "pausa") == 0) throw new Aviso("El mod no puso la pausa" + (rp.ContainsKey("error") ? " (" + rp["error"] + ")" : "") + ".");
                P.Esperar(90);   // el visor de repeticiones tarda unos cuadros en frenar
            }
            var siempre = new List<Fila> { new Fila { N = 375, C = 0, V = 1 } }; siempre.AddRange(L.Siempre);   // x375 = medidor de la placa
            int num = 0, g = 0;
            foreach (var grupo in grupos)
            {
                g++; var cam = camaras[grupo.Key]; P.Poner(siempre);
                if (cam.Tipo == "") devolverReal(avisos, false);   // "la que tenga el juego": si una camara anterior de esta lista cambio la de la repeticion, vuelve la de el
                if (cam.Real)
                {
                    if (pausa) avisos.Add("Camara " + g + " (" + cam.Tipo + ") con la escena en pausa: en pausa el juego no reacomoda la camara real de la repeticion, asi que el giro y la distancia pedidos pueden no verse en la foto. Para un encuadre exacto usar cara o cuerpo, o una escena sin pausa.");
                }
                cam.Poner(antes, () => realTocada = true); double[] zona = L.Zona ?? cam.Zona; P.Esperar(L.Cuadros);
                var fijo = P.Valores();   // asi queda todo "como esta" con esta camara: a esto vuelve cada prueba
                string fa, fb, fc; var da = P.Datos(); P.Esperar(20); var db = P.Datos(); double msBase = ms(da, db), fpsBase = fps(da, db);
                using (var b1 = foto(string.Format("{0:00}_como_esta_camara{1}", num, g), dir, out fa))
                {
                    var caja = b1.Caja(zona); var lb = b1.Luz(caja);
                    if (lb[1] < 2) avisos.Add("Camara " + g + ": la foto base esta casi lisa en la zona medida (" + fa + "). Mirala antes de creer estos numeros.");
                    if ((cam.Tipo == "cara" || cam.Tipo == "cuerpo") && db.ContainsKey("sigue_cara") && db["sigue_cara"] != "1") avisos.Add("Camara " + g + ": el mod dice que NO esta siguiendo al jugador (la foto no esta encuadrada).");
                    P.Esperar(Math.Max(10, L.Cuadros / 2)); double ruido; using (var b2 = foto(string.Format("{0:00}_como_esta_repetida_camara{1}", num, g), dir, out fb)) ruido = b1.Dif(b2, caja);
                    Mov movBase = null;
                    if (L.Mov.Count > 0)
                    {
                        Obra.Decir("Camara " + g + ": en movimiento, como esta hoy (" + N(fpsBase, "0") + " cuadros por segundo: unos " + segundosMov(L, cam, fpsBase) + " segundos por prueba)");
                        movBase = mover(L, cam, b1, caja, "Camara " + g + ", como esta hoy", avisos, ruido); guardarMov(dir, string.Format("{0:00}_como_esta_camara{1}", num, g), movBase, null);
                        if (movBase.Hay) avisos.Add("Camara " + g + ", en movimiento como esta hoy: " + string.Join(", ", Enumerable.Range(0, 8).Where(i => !double.IsNaN(movBase.V[i])).Select(i => Mov.Nombres[i] + " " + N(movBase.V[i]))) + ".");
                        double quieto = Math.Max(ruido, double.IsNaN(movBase.V[0]) ? 0 : movBase.V[0]);
                        foreach (int i in new[] { 2, 4, 6 })
                            if (!double.IsNaN(movBase.V[i]) && movBase.V[i] > Math.Max(0.5, 4 * quieto))
                                avisos.Add(string.Format("OJO, camara {0}, como esta hoy: {1} ({2}; sin mover nada cambia {3}). Algo de la imagen depende de lo que paso antes. Fotos en la carpeta mov.", g, Mov.Nombres[i], N(movBase.V[i]), N(quieto)));
                    }
                    var mios = new List<Resultado>();
                    foreach (var q in grupo)
                    {
                        num++; Obra.Decir(num + "/" + L.Pruebas.Count + " " + q.Nombre); bool especial = q.Original || q.SinShader != null, hecha = !especial;
                        // regla del 30/12 (la placa se cayo alternando shaders en una toma a 9 cuadros por segundo): con la placa al tope no se alterna nada
                        string lenta = ": SALTEADA. El juego va a {0} cuadros por segundo (menos de " + N(fpsMin, "0") + "): con la placa al tope no se alterna la imagen original ni se apaga un shader. Probarla en una toma mas liviana.";
                        if (especial && fpsBase < fpsMin) { avisos.Add(q.Nombre + string.Format(lenta, N(fpsBase, "0"))); continue; }
                        string f, puesto = string.Join(", ", q.Filas.Select(x => x.ToString()).Concat(q.Original ? new[] { "bypass=1" } : new string[0]).Concat(q.SinShader != null ? new[] { "sin_shader=" + q.SinShader } : new string[0]));
                        P.Poner(q.Filas);
                        try
                        {
                            if (especial)
                            {   // una cosa por vez, con la imagen ya asentada, y midiendo de nuevo con los valores de ESTA prueba ya puestos
                                var e0 = P.Datos(); P.Esperar(30); double fq = fps(e0, P.Datos());
                                if (fq < fpsMin) avisos.Add(q.Nombre + string.Format(lenta, N(fq, "0")));
                                else if (q.SinShader != null) { P.Pedir("/api/shader?off=" + q.SinShader, ""); hecha = true; }
                                else { bypassMio = true; P.Pedir("/api/bypass?on=1", ""); hecha = true; }
                            }
                            if (hecha)
                            {
                                P.Esperar(L.Cuadros); var a = P.Datos(); P.Esperar(20); var b = P.Datos();
                                using (var ft = foto(string.Format("{0:00}_{1}", num, q.Nombre), dir, out f))
                                {
                                    var l = ft.Luz(caja);
                                    var r = new Resultado { Nombre = q.Nombre, Camara = grupo.Key, Filas = puesto, Archivo = f, Base = fa, Zona = ft.Dif(b1, caja), Todo = ft.Dif(b1, new Rectangle(0, 0, ft.W, ft.H)),
                                        Luz = l[0], LuzBase = lb[0], Quemado = l[2], Caja = new[] { caja.Left / (double)ft.W, caja.Top / (double)ft.H, caja.Right / (double)ft.W, caja.Bottom / (double)ft.H }, Ms = ms(a, b), MsBase = msBase, Fps = fps(a, b) };
                                    if (L.Mov.Count > 0) { var mv = mover(L, cam, ft, caja, q.Nombre, avisos, ruido); var peor = juzgar(r, mv, movBase, ruido); guardarMov(dir, string.Format("{0:00}_{1}", num, q.Nombre), mv, peor); }
                                    mios.Add(r);
                                }
                            }
                        }
                        finally
                        {
                            Obra.Limpiar(() =>
                            {
                                if (bypassMio) { P.Pedir("/api/bypass?on=0", ""); bypassMio = false; }
                                if (q.SinShader != null) P.Pedir("/api/shader?off=0", "");
                            });
                        }
                        if (especial && hecha) P.Esperar(30);
                        // cada prueba parte de lo mismo: lo tocado vuelve al valor que tenia con esta camara
                        var vuelve = q.Filas.Select(x => new Fila { N = x.N, C = x.C, V = fijo[x.N * 4 + x.C] }).ToList(); P.Poner(vuelve);
                        if (q.Filas.Any(x => x.N == 620 && x.C == 3))   // la curva de color (w620) solo vuelve a prender si se mueve otro valor de esa fila (DLL del 24/12)
                        { float z = fijo[620 * 4 + 2]; P.Poner(new[] { new Fila { N = 620, C = 2, V = z + 0.001f } }); P.Esperar(2); P.Poner(new[] { new Fila { N = 620, C = 2, V = z } }); }
                        j.Cuidar(P.Datos());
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
            // Devolver TODO, en orden, aunque se haya cortado o parado en el medio (PARAR no corta esta parte). Cada paso se intenta aunque falle el anterior
            Obra.Limpiar(() =>
            {
                Action<Action> intento = a => { try { a(); } catch (Exception e) { if (!(e is Aviso || e is WebException || e is IOException)) throw; } };
                if (bypassMio) intento(() => P.Pedir("/api/bypass?on=0", ""));
                // el tiempo de la repeticion, antes de soltar la pausa (solo se mueve en pausa)
                if (!double.IsNaN(tiempo0))
                {
                    try { if (Math.Abs(P.TiempoPos() - tiempo0) > 0.02) P.TiempoA("ir=" + N(tiempo0, "0.####")); }
                    catch (Exception e)
                    {
                        if (!(e is Aviso || e is WebException || e is IOException)) throw;
                        avisos.Add("OJO: la repeticion no volvio al momento de partida (" + e.Message + "). Si queda en pausa, el mod la devuelve solo al cerrar la prueba.");
                    }
                }
                // la curva de color (w620): si esta corrida la toco, al devolverla hay que mover otro valor de su fila para que vuelva a prender (DLL del 24/12)
                intento(() =>
                {
                    if (L.Pruebas.SelectMany(x => x.Filas).Concat(L.Siempre).Any(x => x.N == 620 && x.C == 3))
                    { float z = antes[620 * 4 + 2]; P.Poner(new[] { new Fila { N = 620, C = 3, V = antes[620 * 4 + 3] }, new Fila { N = 620, C = 2, V = z + 0.001f } }); P.Esperar(2); P.Poner(new[] { new Fila { N = 620, C = 2, V = z } }); P.Esperar(2); }
                });
                intento(() => P.Pedir("/api/pausa?on=0", ""));
                devolverReal(avisos, true);   // todavia dentro de la prueba: la camara libre que apaga el cambio de camara vuelve con el fin de la prueba
                bool cerrada = false;        // el mod devuelve todo lo tocado (valores, shader apagado, camara de la repeticion)
                for (int i = 0; i < 3 && !cerrada; i++) { try { P.Pedir("/api/prueba?on=0", ""); cerrada = true; } catch (WebException) { Thread.Sleep(500); } catch (IOException) { Thread.Sleep(500); } }
                if (!cerrada) { string m = "OJO: no pude avisarle al mod que la prueba termino (el juego no contesta). El mod devuelve todo solo a los 30 segundos sin pedidos."; avisos.Add(m); Obra.Decir(m); }
            });
        }
        // lo que esta corrida toco (valores de las pruebas, los de "siempre", la camara y el medidor) tiene que haber vuelto
        P.Esperar(3); var ahora = P.Valores(); var tocado = new HashSet<int>(L.Pruebas.SelectMany(x => x.Filas).Concat(L.Siempre).Select(x => x.N * 4 + x.C)) { 344 * 4, 346 * 4, 375 * 4 };
        var mal = tocado.Where(k => antes.ContainsKey(k) && Math.Abs(ahora[k] - antes[k]) > 1e-6).Select(k => new Fila { N = k / 4, C = k % 4, V = ahora[k] } + " (antes " + antes[k].ToString("0.####", Mod.Inv) + ")").ToList();
        avisos.Add(mal.Count == 0 ? "Todo volvio a como estaba antes de la prueba." : "OJO, estos valores NO volvieron: " + string.Join(", ", mal.Take(12)) + (mal.Count > 12 ? " y " + (mal.Count - 12) + " mas" : ""));
        if (res.Count == 0) { foreach (var a in avisos) Obra.Decir(a); throw new Aviso("No quedo ninguna prueba hecha."); }
        Hojas.Escribir(dir, Path.GetFileNameWithoutExtension(lista), res, avisos, Mod.Txt(d0, "escena"));
        foreach (var a in avisos) Obra.Decir(a);
        Obra.Decir("Resultados: " + dir); return dir;
    }
    // ---------------------------------------------------------------- TOMAS FIJAS
    // Una toma fija = un momento exacto de la repeticion + una camara + la foto de referencia (tomas\NOMBRE\base.jpg y toma.txt).
    // Comparar = volver a ese momento y a esa camara, sacar la foto y decir si la imagen cambio y donde. Sirve para el antes / despues de
    // un cambio hecho con el juego abierto (un valor, un shader, una textura, un modelo). Al terminar, el momento, la camara y la pausa vuelven.
    // LIMITE DE HOY: el "momento" que informa el mod es una cuenta corrida desde que se abrio el juego, no un lugar fijo de la grabacion.
    // Por eso una toma vale mientras no se cierre el juego ni esa repeticion; despues hay que guardarla de nuevo (el programa lo avisa).
    static readonly string[] reservados = { "todas", "con", "prn", "aux", "nul", "nombre_del_camino" };
    static string Nom(string n)
    {
        if (n == null || n == "" || n.Length > 60 || n.Any(c => !(char.IsLetterOrDigit(c) && c < 128 || c == '_' || c == '-'))) throw new Aviso("El nombre de una toma lleva solo letras, numeros, _ y - : " + n);
        if (reservados.Contains(n.ToLowerInvariant()) || n.StartsWith("com", StringComparison.OrdinalIgnoreCase) && n.Length == 4 || n.StartsWith("lpt", StringComparison.OrdinalIgnoreCase) && n.Length == 4) throw new Aviso("Ese nombre no sirve para una toma: escribi otro (" + n + ").");
        return n;
    }
    public static string[] ListaTomas(string dirEstudio)
    {
        string d = Path.Combine(dirEstudio, "tomas"); if (!Directory.Exists(d)) return new string[0];
        return Directory.GetDirectories(d).Where(x => File.Exists(Path.Combine(x, "toma.txt")) && File.Exists(Path.Combine(x, "base.jpg"))).Select(Path.GetFileName).Where(x => x.All(c => char.IsLetterOrDigit(c) && c < 128 || c == '_' || c == '-')).OrderBy(x => x).ToArray();
    }
    double irA(double pos)
    {
        double p = P.TiempoPos();
        for (int i = 0; i < 80 && Math.Abs(pos - p) > 100; i++) { Obra.Seguir(); p = P.TiempoA("mover=" + (pos > p ? "100" : "-100")); }   // el mod mueve hasta 120 cuadros por pedido
        if (Math.Abs(pos - p) > 100) throw new AvisoTiempo("Ese momento de la repeticion queda demasiado lejos (" + N(pos, "0") + ", y esta en " + N(p, "0") + ").");
        return Math.Abs(pos - p) > 0.02 ? P.TiempoA("ir=" + N(pos, "0.####")) : p;
    }
    // la camara de la repeticion que tiene puesta el juego, en un renglon (para saber despues si es la misma); "" si no se puede leer
    string camaraJuego()
    {
        try { var r = P.Repcam(); return Mod.Num(r, "ok") == 0 && r.ContainsKey("ok") ? "" : (int)Mod.Num(r, "modo") + " " + (int)Mod.Num(r, "objetivo") + " " + N(Mod.Num(r, "giro"), "0.#") + " " + N(Mod.Num(r, "zoom"), "0.#"); }
        catch (Aviso) { return ""; }
    }
    // devuelve cuantas tomas NO quedaron iguales (0 = todas iguales)
    public int Tomas(List<string> nombres, bool guardar, string camTexto)
    {
        string raiz = Path.Combine(j.Dir, "tomas"); foreach (var n in nombres) Nom(n);
        if (nombres.Count == 0) throw new Aviso("No hay ninguna toma fija guardada (EstudioCmd toma guardar NOMBRE).");
        var fichas = new Dictionary<string, Ini>(); var camaras = new Dictionary<string, Camara>(); var momentos = new Dictionary<string, double>();
        foreach (var n in nombres)   // todo se lee y se revisa antes de tocar nada
        {
            string f = Path.Combine(Path.Combine(raiz, n), "toma.txt");
            if (guardar) camaras[n] = new Camara(P, camTexto ?? "");
            else
            {
                if (!File.Exists(f) || !File.Exists(Path.Combine(Path.Combine(raiz, n), "base.jpg"))) throw new Aviso("No hay una toma guardada con el nombre " + n + ": sin referencia no hay con que comparar.");
                fichas[n] = new Ini(f); camaras[n] = new Camara(P, fichas[n].Uno("camara")); double mo;
                if (!double.TryParse(fichas[n].Uno("momento"), NumberStyles.Float, Mod.Inv, out mo)) throw new Aviso("La toma " + n + " tiene la ficha rota (toma.txt): guardala de nuevo.");
                momentos[n] = mo;
            }
            // en pausa el juego no reacomoda la camara real de la repeticion: el encuadre no seria el pedido
            if (camaras[n].Real) throw new Aviso("Para una toma fija la camara va como cara, cuerpo o libre (o nada = la que tenga el juego): las camaras baja / alta no se reacomodan con la repeticion en pausa.");
        }
        j.NoOnline(); var d0 = P.Datos(); j.Cuidar(d0);
        if (Mod.Num(P.Json("/api/ping"), "bypass") != 0) throw new Aviso("El mod esta mostrando la imagen original del juego (bypass): apagalo y volve a pedirlo.");
        try { tiempo0 = P.TiempoPos(); } catch (AvisoTiempo) { throw new Aviso("Una toma fija necesita una repeticion abierta: es lo unico que vuelve exacto al mismo momento."); }
        var antes = P.Valores(); var avisos = new List<string>(); int distintas = 0; string partido = j.Partido(), sesion = j.Sesion(); bool bien = false;
        if (camaras.Values.Any(c => c.Tipo == "") && antes.ContainsKey(344 * 4) && antes[344 * 4] > 0.5f)
            throw new Aviso("La camara libre esta prendida y su lugar no se puede guardar. Apagala, o pedi la toma con una camara escrita (cara, cuerpo o libre x y z giro altura).");
        try
        {
            P.Pedir("/api/prueba?on=1", "");
            var rp = P.Nuevo("/api/pausa", "on=1", "la pausa de la repeticion");
            if (Mod.Num(rp, "pausa") == 0) throw new Aviso("El mod no puso la pausa" + (rp.ContainsKey("error") ? " (" + rp["error"] + ")" : "") + ".");
            P.Esperar(90);
            foreach (var n in nombres)
            {
                j.Cuidar(P.Datos()); string dir = Path.Combine(raiz, n), hist = Path.Combine(dir, "historial.txt"), hoy = DateTime.Now.ToString("yyyy-MM-dd HH:mm"); var cam = camaras[n]; Ini ficha = guardar ? null : fichas[n];
                Action<string, string> anotar = (ver, linea) => { File.AppendAllText(hist, hoy + " | " + ver + " | " + linea + "\r\n"); Obra.Decir("Toma " + n + ": " + ver + ". " + linea + "."); };
                if (!guardar && ficha.Uno("sesion") != "" && sesion != "" && ficha.Uno("sesion") != sesion)
                { distintas++; anotar("NO SE PUEDE COMPARAR", "el juego se cerro y se abrio de nuevo desde que se guardo: el momento de la repeticion ya no es el mismo. Guardala de nuevo (con la DLL de hoy una toma vale mientras el juego siga abierto)"); continue; }
                double pos = guardar ? tiempo0 : momentos[n], llego;
                try { llego = irA(pos); }
                catch (AvisoTiempo e) { if (guardar) throw; distintas++; anotar("NO SE PUEDE COMPARAR", "no pude llevar la repeticion al momento de la toma (" + e.Message + ")"); continue; }
                cam.Poner(antes); P.Esperar(40);
                string camJuego = cam.Tipo == "" ? camaraJuego() : "";
                byte[] ja = P.Foto("toma_" + n); P.Esperar(20); byte[] jb = P.Foto("toma_" + n + "_repetida");
                using (var a = new Foto(ja)) using (var b = new Foto(jb))
                {
                    int nx, ny; var todo = a.Caja(null); var mr = Vista.Mapa(a, b); var rv = Vista.Resumen(mr); var rb = Vista.Bloques(mr, a.W, a.H, out nx, out ny);
                    if (guardar)
                    {
                        if (a.Luz(todo)[1] < 2) throw new Aviso("La foto esta casi lisa (pantalla negra o de carga?): no la guardo como referencia.");
                        Directory.CreateDirectory(dir); bool habia = File.Exists(Path.Combine(dir, "base.jpg"));
                        if (habia) foreach (var v in new[] { "base.jpg", "toma.txt" }) { string q = Path.Combine(dir, v), w = Path.Combine(dir, Path.GetFileNameWithoutExtension(v) + "_anterior" + Path.GetExtension(v)); if (File.Exists(q)) File.Copy(q, w, true); }
                        foreach (var v in new[] { "ultima.jpg", "dif.jpg" }) { string q = Path.Combine(dir, v); if (File.Exists(q)) File.Delete(q); }
                        File.WriteAllBytes(Path.Combine(dir, "base.jpg"), ja);
                        File.WriteAllText(Path.Combine(dir, "toma.txt"), "; toma fija del Estudio. No cambiar a mano: se guarda de nuevo con  EstudioCmd toma guardar " + n + "\r\ncamara = " + cam.Texto + "\r\ncamara_juego = " + camJuego + "\r\nmomento = " + N(llego, "0.####") +
                            "\r\nruido = " + N(a.Dif(b, todo), "0.###") + "\r\nruido_visible = " + N(rv[0], "0.###") + "\r\ntamano = " + a.W + "x" + a.H + "\r\npartido = " + partido + "\r\nsesion = " + sesion + "\r\nfecha = " + hoy + "\r\n", new UTF8Encoding(false));
                        File.AppendAllText(hist, hoy + " | GUARDADA | momento " + N(llego, "0.#") + " | " + partido + "\r\n");
                        Obra.Decir("Toma " + n + " guardada: momento " + N(llego, "0.#") + ", camara " + (cam.Texto == "" ? "la del juego" : cam.Texto) + ", " + a.W + "x" + a.H + ". Sin tocar nada la imagen cambia " + N(rv[0]) + "." + (habia ? " Ya habia una con ese nombre: quedo como base_anterior.jpg." : ""));
                        continue;
                    }
                    using (var r = new Foto(File.ReadAllBytes(Path.Combine(dir, "base.jpg"))))
                    {
                        File.WriteAllBytes(Path.Combine(dir, "ultima.jpg"), ja);
                        if (r.W != a.W || r.H != a.H) { distintas++; anotar("NO SE PUEDE COMPARAR", "la toma se guardo a " + r.W + "x" + r.H + " y el juego esta a " + a.W + "x" + a.H + ": guardala de nuevo"); continue; }
                        if (cam.Tipo == "" && ficha.Uno("camara_juego") != "" && camJuego != ficha.Uno("camara_juego"))
                        { distintas++; anotar("NO SE PUEDE COMPARAR", "la camara del juego no es la de la toma (modo, jugador, giro, zoom: al guardar " + ficha.Uno("camara_juego") + "; ahora " + (camJuego == "" ? "no se pudo leer" : camJuego) + ")"); continue; }
                        var m = Vista.Mapa(r, a); var v = Vista.Resumen(m); var vb = Vista.Bloques(m, a.W, a.H, out nx, out ny); File.WriteAllBytes(Path.Combine(dir, "dif.jpg"), Vista.Calor(r, m));
                        // Piso = 3 veces lo que la imagen cambia sola (entre las dos fotos de hoy y lo medido al guardar). Por zonas, cada cuadradito se
                        // compara con SU propio ruido: asi algo que parpadea en un rincon no tapa un cambio en otro lado. Los que parpadean mucho no se miran.
                        double pm = 3 * Math.Max(rv[0], double.Parse(ficha.Uno("ruido_visible", "0"), Mod.Inv)) + 0.15; int parpadean = 0, cambiados = 0, peor = -1; double exceso = 0;
                        for (int i = 0; i < vb.Length; i++)
                        {
                            if (rb[i] > 10) { parpadean++; continue; }
                            double e = vb[i] - (3 * rb[i] + 1.5); if (e <= 0) continue; cambiados++; if (e > exceso) { exceso = e; peor = i; }
                        }
                        bool global = v[0] > pm; string ver, linea = "cambio medio " + N(v[0]) + " (piso " + N(pm) + "), se nota en el " + N(v[1], "0.0") + " % de la imagen";
                        if (vb.Length > 0 && parpadean * 4 > vb.Length) { ver = "NO SE PUEDE DECIR"; linea += ". Mas de un cuarto de la imagen cambia sola de una foto a la otra (algo se mueve con la repeticion en pausa)"; distintas++; }
                        else
                        {
                            // "en una zona" = pocos cuadraditos cambiaron (un objeto, una textura); si no, cambio la imagen entera (luz, color)
                            ver = !global && cambiados == 0 ? "IGUAL" : cambiados > 0 && cambiados * 20 < vb.Length ? "CAMBIO EN UNA ZONA" : "CAMBIO"; if (ver != "IGUAL") distintas++;
                            if (peor >= 0) linea += ", lo mas fuerte a " + N(100.0 * (peor % nx * (Vista.B / 2) + Vista.B / 2) / a.W, "0") + " % del ancho y " + N(100.0 * (peor / nx * (Vista.B / 2) + Vista.B / 2) / a.H, "0") + " % del alto (" + N(vb[peor]) + ")";
                            else if (global) linea += ", parejo en toda la imagen";
                            if (parpadean > 0) linea += ". " + parpadean + " zonas chicas parpadean solas y no se miraron";
                            if (ver != "IGUAL" && v[1] > 50) linea += ". Si cerraste y volviste a abrir la repeticion desde que la guardaste, el momento ya no es el mismo: guardala de nuevo";
                        }
                        if (ficha.Uno("partido") != "" && ficha.Uno("partido") != partido) linea += ". OJO: la escena no es la misma (al guardar: " + ficha.Uno("partido") + "; ahora: " + partido + ")";
                        if (Math.Abs(llego - pos) > 0.05) linea += ". OJO: el momento quedo en " + N(llego, "0.##") + " y la toma es de " + N(pos, "0.##");
                        anotar(ver, linea);
                    }
                }
            }
            bien = true;
        }
        finally
        {
            Obra.Limpiar(() =>
            {
                Action<Action> intento = a => { try { a(); } catch (Exception e) { if (!(e is Aviso || e is WebException || e is IOException)) throw; } };
                try { if (Math.Abs(P.TiempoPos() - tiempo0) > 0.02) irA(tiempo0); }
                catch (Exception e) { if (!(e is Aviso || e is WebException || e is IOException)) throw; avisos.Add("OJO: la repeticion no volvio al momento de partida (" + e.Message + ")."); }
                intento(() => P.Pedir("/api/pausa?on=0", ""));
                bool cerrada = false;
                for (int i = 0; i < 3 && !cerrada; i++) { try { P.Pedir("/api/prueba?on=0", ""); cerrada = true; } catch (WebException) { Thread.Sleep(500); } catch (IOException) { Thread.Sleep(500); } }
                if (!cerrada) avisos.Add("OJO: no pude avisarle al mod que termine (el juego no contesta). El mod devuelve todo solo a los 30 segundos sin pedidos.");
            });
            if (!bien) foreach (var a in avisos) Obra.Decir(a);   // si se corto, que igual se lea lo que no volvio
        }
        P.Esperar(3); var ahora = P.Valores();
        var mal = new[] { 344 * 4, 346 * 4 }.Where(k => antes.ContainsKey(k) && Math.Abs(ahora[k] - antes[k]) > 1e-6).Select(k => "x" + k / 4).ToList();
        if (mal.Count > 0) avisos.Add("OJO, la camara libre NO volvio a como estaba: " + string.Join(", ", mal));
        foreach (var a in avisos) Obra.Decir(a);
        Hojas.Tomas(raiz);
        if (!guardar) Obra.Decir(distintas == 0 ? (nombres.Count == 1 ? "La toma esta IGUAL que la referencia." : "Las " + nombres.Count + " tomas estan IGUAL que la referencia.") : distintas + " de " + nombres.Count + " tomas NO quedaron iguales. Para verlas: " + Path.Combine(raiz, "index.html"));
        return distintas;
    }
}

static class Hojas   // lo que queda para mirar: resultados.txt, hoja_N.jpg (antes | despues) e index.html
{
    static string N(double v, string f = "0.00") { return v.ToString(f, Mod.Inv); }
    static string Linea(Resultado r)
    {
        return string.Format("{0}: {1}. Cambio en la zona {2} (se nota desde {3}), en toda la imagen {4}. Brillo de la zona {5} -> {6}. Quemado {7} %.{8}", r.Nombre, r.Veredicto, N(r.Zona), N(r.Umbral), N(r.Todo), N(r.LuzBase, "0"), N(r.Luz, "0"), N(r.Quemado, "0.0"),
            r.Ms > 0 ? string.Format(" Placa {0} -> {1} ms por cuadro ({2}{3}).", N(r.MsBase), N(r.Ms), r.Ms >= r.MsBase ? "+" : "", N(r.Ms - r.MsBase)) : "") + string.Format(" {0} cuadros por segundo.", N(r.Fps, "0")) + (r.MovTexto == "" ? "" : " " + r.MovTexto);
    }
    // tomas\index.html: cada toma con su referencia, la ultima foto, donde cambio y su historial
    public static void Tomas(string raiz)
    {
        if (!Directory.Exists(raiz)) return; var h = new StringBuilder();
        h.Append("<!doctype html><meta charset=\"utf-8\"><title>Tomas fijas</title><style>body{font-family:Segoe UI,Arial,sans-serif;background:#181818;color:#ddd;margin:16px}img{width:32%;border:1px solid #444}pre{color:#aaa;white-space:pre-wrap}h2{margin:18px 0 4px}small{color:#888}</style><h1>Tomas fijas del Estudio</h1><p><small>Izquierda: referencia guardada. Medio: la ultima foto. Derecha: en rojo, donde cambio.</small></p>");
        foreach (var d in Directory.GetDirectories(raiz).OrderBy(x => x))
        {
            if (!File.Exists(Path.Combine(d, "base.jpg"))) continue; string n = Path.GetFileName(d), hist = Path.Combine(d, "historial.txt");
            h.Append("<h2>" + WebUtility.HtmlEncode(n) + "</h2>");
            foreach (var f in new[] { "base.jpg", "ultima.jpg", "dif.jpg" }) if (File.Exists(Path.Combine(d, f))) h.Append("<img src=\"" + n + "/" + f + "?" + File.GetLastWriteTimeUtc(Path.Combine(d, f)).Ticks + "\"> ");
            if (File.Exists(hist)) { var l = File.ReadAllLines(hist); h.Append("<pre>" + WebUtility.HtmlEncode(string.Join("\n", l.Skip(Math.Max(0, l.Length - 8)))) + "</pre>"); }
        }
        File.WriteAllText(Path.Combine(raiz, "index.html"), h.ToString(), new UTF8Encoding(false));
    }
    public static void Escribir(string dir, string titulo, List<Resultado> res, List<string> avisos, string escena)
    {
        var t = new StringBuilder("Estudio: " + titulo + "   " + DateTime.Now.ToString("dd/MM/yyyy HH:mm") + "   escena del juego: " + escena + "\r\n\r\n");
        foreach (var a in avisos) t.Append("* " + a + "\r\n");
        t.Append("\r\nCada foto se compara con \"como esta\" (misma camara, sin tocar nada). El cambio va de 0 a 255; por debajo de \"se nota desde\" es ruido de la imagen.\r\n\r\n");
        foreach (var r in res) t.Append(Linea(r) + "\r\n    valores: " + (r.Filas == "" ? "(ninguno)" : r.Filas) + (r.Camara == "" ? "" : "    camara: " + r.Camara) + "\r\n    fotos: " + r.Base + " | " + r.Archivo + "\r\n");
        File.WriteAllText(Path.Combine(dir, "resultados.txt"), t.ToString(), new UTF8Encoding(true));

        Func<string, string> h = System.Net.WebUtility.HtmlEncode;
        var w = new StringBuilder("<!doctype html><meta charset=utf-8><title>" + h(titulo) + "</title><style>body{background:#151515;color:#ddd;font:15px sans-serif;margin:18px}img{width:49%;cursor:pointer}h2{margin:26px 0 4px}.si{color:#7d6}.no{color:#999}.mal{color:#f96}p{margin:4px 0}</style>");
        w.Append("<h1>" + h(titulo) + "</h1><p>Escena del juego: " + h(escena) + ". Izquierda como esta, derecha con el cambio. Mantene apretada la foto de la derecha para ver el antes en el mismo lugar.</p>");
        foreach (var a in avisos) w.Append("<p>" + h(a) + "</p>");
        foreach (var r in res)
            w.Append("<h2 class=" + (r.MovPeor ? "mal" : r.Veredicto == "ACTUA" ? "si" : "no") + ">" + h(r.Nombre) + ": " + r.Veredicto + (r.MovPeor ? " (en movimiento empeora)" : "") + "</h2><p>" + h(Linea(r)) + "</p><p>" + h(r.Filas) + "</p><img src=\"" + r.Base + "\"><img src=\"" + r.Archivo + "\" onmousedown=\"this.src='" + r.Base + "'\" onmouseup=\"this.src='" + r.Archivo + "'\" onmouseleave=\"this.src='" + r.Archivo + "'\">");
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
