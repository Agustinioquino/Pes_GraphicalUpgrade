// ESTUDIO (24/12/2026). Agustin: "un .exe que sirva como vista de renderizado [...] que funcione enteramente con Fox Engine".
// No dibuja nada propio: maneja el PES de verdad. Lo abre, lo lleva solo a una escena fija, le pide que cargue cosas, cambia valores del
// mod, saca las fotos del juego y arma el antes / despues. Con ventana (Estudio.exe) o por ordenes (EstudioCmd.exe), que es como lo usa Claude.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net;
using System.Threading;
using System.Windows.Forms;

static class Programa
{
    const string Ayuda = @"Estudio: usa el PES real para probar luz, render y archivos.

  estado                         como esta el juego ahora (pantalla, escena, placa)
  revisar                        que esta instalado y que falta, pieza por pieza (programa, Sider, mod, juego)
  escena NOMBRE                  abre el juego si hace falta, le pide lo de escenas\NOMBRE.txt y lo lleva solo hasta ahi
  probar LISTA [ESCENA]          corre pruebas\LISTA.txt: fotos, medidas y antes / despues en resultados\
                                 con un renglon ""movimiento | todo"" tambien prueba cada cambio girando y acercando la camara y moviendo el tiempo
  foto [ARCHIVO.jpg]             una foto del juego como esta
  toma guardar NOMBRE [camara]   toma fija: guarda la foto de referencia de este momento de la repeticion (tomas\NOMBRE)
  toma comparar NOMBRE | todas   vuelve a ese momento y esa camara, saca la foto y dice si la imagen cambio y donde (tomas\index.html)
  tomas                          las tomas fijas guardadas
  cargar clave=valor ...         pedirle al juego: estadio=9 hora=dia clima=sol estacion=verano carpeta=C:\x anotar=texto
                                 ""archivo=nombre_o_ruta_en_el_juego > C:\mi_archivo""   (vale para lo proximo que el juego cargue)
  soltar                         sacar el pedido y desenchufar el mando fingido
  anotado                        lo que el modulo de Sider anoto desde el ultimo pedido
  pantalla                       en que pantalla del menu esta el juego (y los 5 textos del nodo; 'campo N' elige cual es el nombre)
  apretar BOTON [BOTON ...]      A B X Y START BACK ARRIBA ABAJO IZQ DER LB RB L3 R3 (mantener: A:800; juntos: LB+RB)
  ir CAMINO                      recorre caminos\CAMINO.txt
  grabar / guardar NOMBRE        anota los botones que se aprietan (los tuyos o los de 'apretar') y los guarda como camino
  ventana                        abre la ventana";

    [STAThread]
    static int Main(string[] a)
    {
        ServicePointManager.DefaultConnectionLimit = 8;
        string dir = AppDomain.CurrentDomain.BaseDirectory; bool consola = Path.GetFileNameWithoutExtension(Environment.GetCommandLineArgs()[0]).EndsWith("Cmd", StringComparison.OrdinalIgnoreCase);
        try
        {
            var j = new Juego(dir);
            if (a.Length == 0 && consola) { Console.WriteLine(Ayuda); return 0; }
            if (a.Length == 0 || a[0] == "ventana") { Application.EnableVisualStyles(); using (var v = new Ventana(j, a.Length > 1 && a[1] == "--probar")) Application.Run(v); return 0; }
            Console.CancelKeyPress += (s, e) => { e.Cancel = true; Obra.Parar = true; };   // Ctrl+C: termina ordenado (devuelve valores, suelta el mando)
            return Orden(j, a);
        }
        catch (Aviso e) { Console.WriteLine(e.Message); return 1; }
        catch (WebException e) { Console.WriteLine("El juego no contesta (" + e.Message + "). Esta abierto, con el mod y el panel prendido?"); return 1; }
        catch (Exception e) { Console.WriteLine("ERROR del programa: " + e); return 2; }
    }

    public static int Orden(Juego j, string[] a)
    {
        string que = a[0].ToLowerInvariant(), uno = a.Length > 1 ? a[1] : null;
        Action<int> falta = n => { if (a.Length < n + 1) throw new Aviso("Falta un dato. Sin ordenes muestra la ayuda."); };
        switch (que)
        {
            case "estado": Console.WriteLine(Estado(j)); break;
            case "revisar": { var r = j.Revisar(); foreach (var l in r) Console.WriteLine(l); return r.Any(l => l.StartsWith("FALTA", StringComparison.Ordinal)) ? 1 : 0; }
            case "abrir": j.Abrir(); Console.WriteLine(Estado(j)); break;
            case "pantalla": { var p = j.P.Pantalla(); Console.WriteLine(p + (p.Campos == "" ? "" : "\r\nTextos del nodo: " + p.Campos)); break; }
            case "campo": falta(1); j.P.Pedir("/api/mando?campo=" + int.Parse(uno), ""); Thread.Sleep(300); Console.WriteLine(j.P.Pantalla()); break;
            case "escena": falta(1); j.Escena(uno); Console.WriteLine(Estado(j)); break;
            case "probar": { falta(1); Ini e = a.Length > 2 ? j.Escena(a[2]) : null; new Corrida(j).Correr(uno, e); break; }
            case "tomas": { var t = Corrida.ListaTomas(j.Dir); Console.WriteLine(t.Length == 0 ? "No hay tomas fijas guardadas." : string.Join("\r\n", t)); break; }
            case "toma":
            {
                // toma guardar NOMBRE [camara ...]   |   toma comparar NOMBRE o todas
                falta(2); string orden = uno.ToLowerInvariant();
                if (orden == "guardar") new Corrida(j).Tomas(new List<string> { a[2] }, true, string.Join(" ", a.Skip(3)));
                else if (orden == "comparar") return new Corrida(j).Tomas(a[2].ToLowerInvariant() == "todas" ? Corrida.ListaTomas(j.Dir).ToList() : new List<string> { a[2] }, false, null) == 0 ? 0 : 3;   // 3 = alguna toma no quedo igual (1 y 2 son errores)
                else throw new Aviso("Va: toma guardar NOMBRE [camara]   o   toma comparar NOMBRE   o   toma comparar todas");
                break;
            }
            case "foto": { var b = j.P.Foto("foto"); string f = Path.GetFullPath(uno ?? Path.Combine(j.Dir, "foto.jpg")); File.WriteAllBytes(f, b); Console.WriteLine(f); break; }
            case "cargar":
            {
                falta(1); var p = new Pedido();
                foreach (var x in a.Skip(1)) { int i = x.IndexOf('='); if (i < 1) throw new Aviso("Va clave=valor: " + x); p.Agregar(x.Substring(0, i), x.Substring(i + 1)); }
                j.Cargar(p); break;
            }
            case "soltar": j.Soltar(); Console.WriteLine("Pedido y mando soltados."); break;
            case "anotado": foreach (var l in j.Anotado()) Console.WriteLine(l); break;
            case "apretar": falta(1); foreach (var b in a.Skip(1)) { j.Apretar(b); Thread.Sleep(700); Console.WriteLine(b + " -> " + j.P.Pantalla()); } break;
            case "ir": falta(1); j.Ir(uno); break;
            case "grabar": j.Grabar(true); Console.WriteLine("Anotando botones. Al llegar a la escena: guardar NOMBRE"); break;
            case "guardar": falta(1); Console.WriteLine("Camino guardado: " + j.GuardarCamino(uno)); break;
            default: throw new Aviso("No conozco \"" + a[0] + "\".\r\n\r\n" + Ayuda);
        }
        return 0;
    }

    public static string Estado(Juego j)
    {
        if (!j.P.Vive()) return j.Abierto ? "El juego esta abierto pero el mod no contesta (todavia esta cargando, o el panel esta apagado)." : "El juego esta cerrado.";
        var d = j.P.Datos(); string s;
        try { var p = j.P.Pantalla(); s = "Pantalla: " + p + (p.Online ? "  MODO ONLINE (el Estudio no toca nada)" : "") + (p.Gancho ? "" : "  (el mod no pudo engancharse al juego: sin nombre de pantalla)") + (p.Adelante ? "" : "  (el juego no esta adelante)"); }
        catch (Aviso e) { s = e.Message + " Las fotos y las pruebas andan igual; llevar el juego solo, no."; }
        int t = j.Temperatura();
        return s + "\r\nEscena: " + Mod.Txt(d, "escena") + ". Partido: " + j.Partido() + ".\r\nPlaca: " + Mod.Txt(d, "vram_mb") + " de " + Mod.Txt(d, "vram_tope_mb") + " MB" + (t > 0 ? ", " + t + " grados" : "") + ". Shaders fallidos: " + Mod.Txt(d, "shaders_fallidos") + "." +
            (Mod.Num(d, "menu") != 0 ? "\r\nEl menu del mod esta abierto." : "") + (d.ContainsKey("error_shader") && d["error_shader"] != "" ? "\r\nERROR DE SHADER: " + d["error_shader"] : "");
    }
}

class Ventana : Form
{
    readonly Juego j; readonly ListBox escenas = new ListBox(), pruebas = new ListBox(); readonly TextBox registro = new TextBox(), camino = new TextBox(); readonly PictureBox foto = new PictureBox(); readonly CheckBox vivo = new CheckBox(); volatile bool enVivo; readonly Label estado = new Label();
    readonly List<Button> botones = new List<Button>(); readonly Button parar; readonly System.Windows.Forms.Timer reloj = new System.Windows.Forms.Timer(); Thread obra; volatile bool mirando; bool cerrando; int sinMirar;

    public Ventana(Juego juego, bool probar)
    {
        j = juego; Text = "Estudio: el PES real como motor de render"; ClientSize = new Size(1180, 720); MinimumSize = new Size(900, 560); Font = new Font("Segoe UI", 9.5f);
        var izq = new Panel { Dock = DockStyle.Left, Width = 250, Padding = new Padding(8) }; int y = 8;
        Func<string, Control> titulo = t => { var l = new Label { Text = t, Left = 8, Top = y, Width = 230, Height = 18, Font = new Font(Font, FontStyle.Bold) }; izq.Controls.Add(l); y += 20; return l; };
        Func<string, Action, Button> boton = (t, f) =>
        {
            var b = new Button { Text = t, Left = 8, Top = y, Width = 230, Height = 28 }; b.Click += (s, e) => Hacer(f); izq.Controls.Add(b); botones.Add(b); y += 32; return b;
        };
        titulo("Escenas"); escenas.SetBounds(8, y, 230, 110); izq.Controls.Add(escenas); y += 114;
        boton("Llevar el juego a esta escena", () => { j.Escena(Elegido(escenas, "una escena")); Mostrar(j.P.Foto("escena")); });
        y += 6; titulo("Listas de pruebas"); pruebas.SetBounds(8, y, 230, 130); izq.Controls.Add(pruebas); y += 134;
        // la escena elegida en la lista de arriba da la camara y la pausa (no se vuelve a cargar: se prueba donde este el juego)
        boton("Probar esta lista aca", () => { string es = null; Invoke((Action)(() => es = escenas.SelectedItem as string)); string d = new Corrida(j).Correr(Elegido(pruebas, "una lista"), es == null ? null : new Ini(j.En("escenas", es))); Mostrar(File.ReadAllBytes(Path.Combine(d, "hoja_1.jpg"))); Process.Start(Path.Combine(d, "index.html")); });
        boton("Foto del juego ahora", () => Mostrar(j.P.Foto("foto")));
        // tomas fijas: el nombre se escribe en el cuadro de abajo (el mismo del camino)
        boton("Guardar esta vista como toma fija", () => new Corrida(j).Tomas(new List<string> { Texto(camino) }, true, CamaraElegida()));
        boton("Comparar con las tomas fijas", () => { new Corrida(j).Tomas(Corrida.ListaTomas(j.Dir).ToList(), false, null); Process.Start(Path.Combine(Path.Combine(j.Dir, "tomas"), "index.html")); });
        boton("Abrir la carpeta de resultados", () => { string d = Path.Combine(j.Dir, "resultados"); Directory.CreateDirectory(d); Process.Start(d); });
        boton("Revisar que esta puesto y que falta", () => { foreach (var l in j.Revisar()) Obra.Decir(l); });
        y += 6; titulo("Nombre (camino nuevo o toma fija)"); camino.SetBounds(8, y, 230, 24); camino.Text = "nombre_del_camino"; izq.Controls.Add(camino); y += 28;
        boton("1. Empezar a anotar mis botones", () => { j.Grabar(true); Obra.Decir("Anotando. Anda con tu mando hasta la escena y toca el boton 2."); });
        boton("2. Guardar: esta pantalla es la escena", () => Obra.Decir("Camino guardado: " + j.GuardarCamino(camino.Text.Trim())));
        vivo.SetBounds(8, y, 230, 22); vivo.Text = "Imagen en vivo (una foto cada 2 segundos)"; vivo.CheckedChanged += (s, e) => enVivo = vivo.Checked; izq.Controls.Add(vivo); y += 26; izq.AutoScroll = true;
        y += 6; parar = new Button { Text = "PARAR", Left = 8, Top = y, Width = 230, Height = 32, Enabled = false, BackColor = Color.MistyRose }; parar.Click += (s, e) => { Obra.Parar = true; }; izq.Controls.Add(parar);
        estado.Dock = DockStyle.Top; estado.Height = 62; estado.Padding = new Padding(8, 6, 8, 0); estado.Text = "Mirando el juego...";
        registro.Dock = DockStyle.Bottom; registro.Height = 170; registro.Multiline = true; registro.ReadOnly = true; registro.ScrollBars = ScrollBars.Vertical; registro.BackColor = Color.White;
        foto.Dock = DockStyle.Fill; foto.SizeMode = PictureBoxSizeMode.Zoom; foto.BackColor = Color.FromArgb(20, 20, 20);
        Controls.Add(foto); Controls.Add(registro); Controls.Add(estado); Controls.Add(izq);
        Obra.Decir = t => { try { BeginInvoke((Action)(() => registro.AppendText(DateTime.Now.ToString("HH:mm:ss  ") + t + "\r\n"))); } catch (InvalidOperationException) { } };
        Load += (s, e) => { Listar(); if (probar) { var t = new System.Windows.Forms.Timer { Interval = 1500 }; t.Tick += (s2, e2) => Close(); t.Start(); } };
        reloj.Interval = 2000; reloj.Tick += (s, e) => Mirar(); reloj.Start();
        // Cerrar con algo en marcha: primero se para y se devuelve TODO lo tocado (valores, camara, imagen original, pausa, tiempo); recien ahi cierra
        FormClosing += (s, e) =>
        {
            if (obra != null && obra.IsAlive && e.CloseReason == CloseReason.WindowsShutDown) { Obra.Parar = true; return; }   // Windows se apaga: no se lo frena (el mod devuelve todo solo a los 30 s)
            if (obra != null && obra.IsAlive)
            {
                e.Cancel = true; Obra.Parar = true;
                if (!cerrando)
                {
                    cerrando = true; Obra.Decir("Cerrando: devuelvo todo como estaba y cierro...");
                    var t = new System.Windows.Forms.Timer { Interval = 200 }; t.Tick += (s2, e2) => { if (!obra.IsAlive) { t.Stop(); Close(); } }; t.Start();
                }
                return;
            }
            reloj.Stop(); try { j.Soltar(); } catch (Exception) { }
        };
    }
    string Texto(TextBox t) { string s = null; Invoke((Action)(() => s = t.Text.Trim())); return s; }
    // la camara de la escena elegida en la lista (si hay una elegida y tiene camara); si no, la que tenga el juego
    string CamaraElegida() { string es = null; Invoke((Action)(() => es = escenas.SelectedItem as string)); return es == null ? "" : new Ini(j.En("escenas", es)).Uno("camara"); }
    void Listar() { escenas.Items.Clear(); escenas.Items.AddRange(j.Lista("escenas")); pruebas.Items.Clear(); pruebas.Items.AddRange(j.Lista("pruebas")); }
    string Elegido(ListBox l, string que) { string s = null; Invoke((Action)(() => s = l.SelectedItem as string)); if (s == null) throw new Aviso("Elegi " + que + " de la lista."); return s; }
    void Mostrar(byte[] jpg) { var b = new Bitmap(new MemoryStream(jpg)); BeginInvoke((Action)(() => { var v = foto.Image; foto.Image = b; if (v != null) v.Dispose(); })); }

    // el estado se pide en otro hilo: la ventana nunca queda dura esperando al juego
    void Mirar()
    {
        if (mirando) return; mirando = true;
        ThreadPool.QueueUserWorkItem(_ =>
        {
            // Leer el estado le pide los datos al mod, y eso mantiene viva una prueba abierta. Si hay una prueba abierta y este programa no esta trabajando
            // (quedo de una corrida cortada, o es de otro programa), se deja de mirar 40 segundos: asi el mod la cierra y devuelve todo solo a los 30
            bool trabajando = obra != null && obra.IsAlive; string t;
            try
            {
                if (!trabajando && sinMirar > 0) { sinMirar--; t = "El mod tiene una prueba abierta que no es de este programa en este momento: espero a que la cierre solo (30 segundos)."; }
                else
                {
                    t = Programa.Estado(j); if (trabajando) j.Latido(); else if (j.PruebaAbierta()) sinMirar = 20;
                    // imagen en vivo: solo cuando este programa no esta trabajando y no hay una prueba de otro abierta (la foto la saca el mod: no roba el foco)
                    else if (enVivo && j.P.Vive())
                    {
                        // su propio cuidado: una foto que no llega no tapa el estado, y no se pide si justo arranco un trabajo (el mod saca una foto por vez)
                        try { if (!(obra != null && obra.IsAlive)) Mostrar(j.P.Foto("vivo")); } catch (Aviso) { } catch (WebException) { } catch (IOException) { }
                    }
                }
            }
            catch (Exception e) { t = "No pude leer el estado: " + e.Message; }
            try { BeginInvoke((Action)(() => estado.Text = t)); } catch (InvalidOperationException) { }
            mirando = false;
        });
    }
    // cada boton trabaja en otro hilo, de a uno por vez, y siempre termina contando que paso
    void Hacer(Action f)
    {
        if (obra != null && obra.IsAlive) return;
        foreach (var b in botones) b.Enabled = false; parar.Enabled = true; Obra.Parar = false; vivo.Checked = false;   // la imagen en vivo se apaga al trabajar: asi no pisa la foto del resultado
        obra = new Thread(() =>
        {
            try { f(); }
            catch (Aviso e) { Obra.Decir(e.Message); }
            catch (WebException e) { Obra.Decir("El juego no contesta (" + e.Message + ")."); }
            catch (Exception e) { Obra.Decir("ERROR del programa: " + e); }
            try { BeginInvoke((Action)(() => { foreach (var b in botones) b.Enabled = true; parar.Enabled = false; Listar(); })); } catch (InvalidOperationException) { }
        }) { IsBackground = true };
        obra.SetApartmentState(ApartmentState.STA); obra.Start();
    }
}
