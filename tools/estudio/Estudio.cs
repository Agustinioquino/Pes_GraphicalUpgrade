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
  partido LOCAL VISITA [clave=valor ...]   un partido a eleccion sin pasar por los menus (equipos por numero). Se le puede sumar
                                 estadio=61 hora=dia clima=sol estacion=verano juega=local|visita|nadie minutos=5
                                 (sin estadio = el del equipo local; sin juega = vos con el local)
  salir                          sale del partido abierto al menu principal
  equipos                        los numeros de los equipos que tiene cargados el juego
  juego [seguir]                 que esta haciendo el juego: etapa de carga, listas de carga, estadio, ms de placa por etapa del render y la
                                 ultima carga paso a paso. Con ""seguir"" lo va contando hasta Ctrl+C
  frenar ETAPA | de_a_una | no [SEGUNDOS]   frena la proxima carga de partido en una etapa (""frenar"" solo las lista), o en cada una. Maximo 600 s
  seguir                         suelta la carga frenada (con de_a_una: pasa a la etapa que sigue)
  estadio [PARTE si|no]          las partes del estadio cargado: lista, o apaga / prende una (cancha, publico, tribunas...; ""todas si"" devuelve todo)
  ver VISTA [TEXTO]              vistas propias: dibujo (modelos y shaders de este cuadro), pasadas (etapas del render), costo (ms de placa por
                                 shader), registro (lo ultimo del registro del mod), juego. Con TEXTO, solo los renglones que lo digan
  recargar shaders | todo        el mod vuelve a leer y compilar sus shaders (o tambien su configuracion) con el juego abierto
  menu [TEXTO]                   el menu del mod en vivo: tarjetas, interruptores y perillas con su fila, su valor de ahora y su rango
  telon TEXTO | telon no         pone o saca la pantalla de carga del Estudio encima del juego (se va sola a los 40 segundos)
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
            case "partido":
            {
                falta(2); var e = new Ini(); string pd = uno + " " + a[2];
                foreach (var x in a.Skip(3))
                {
                    int i = x.IndexOf('='); if (i < 1) throw new Aviso("Va clave=valor: " + x); string k = x.Substring(0, i).ToLowerInvariant();
                    if (k == "juega" || k == "importancia" || k == "minutos") pd += " " + x.ToLowerInvariant(); else e.Agregar(k, x.Substring(i + 1));
                }
                e.Agregar("partido", pd); e.Agregar("titulo", "Partido " + uno + " contra " + a[2]);
                j.Escena(e, "partido"); Console.WriteLine(Estado(j)); break;
            }
            case "salir": j.Salir(); break;
            case "equipos": Console.WriteLine(j.Equipos()); break;
            case "frenar":
            {
                if (uno == null) { foreach (var f in Juego.Frenos) Console.WriteLine(f[0].PadRight(14) + f[3]); var d = j.P.Etapas(); if (d != null) Console.WriteLine(Juego.EtapasTxt(d)); break; }
                int seg = 120; if (a.Length > 2 && !(int.TryParse(a[2], out seg) && seg >= 5 && seg <= 600)) throw new Aviso("Los segundos van de 5 a 600."); Console.WriteLine(j.Frenar(uno, seg)); break;
            }
            case "seguir": Console.WriteLine(j.SeguirCarga()); break;
            case "estadio":
            {
                if (uno == null) { Console.WriteLine(j.Estadio(null, true)); break; }
                string q = a.Length > 2 ? a[2].ToLowerInvariant() : ""; if (q != "si" && q != "no") throw new Aviso("Va: estadio PARTE si   o   estadio PARTE no"); Console.WriteLine(j.Estadio(uno, q == "si")); break;
            }
            case "ver":
            {
                if (uno == null) { foreach (var v in Juego.Vistas) Console.WriteLine(v[0].PadRight(10) + v[1]); break; }
                string t = j.Vista(uno.ToLowerInvariant()), f = string.Join(" ", a.Skip(2));
                Console.WriteLine(f == "" ? t : string.Join("\r\n", t.Replace("\r\n", "\n").Split('\n').Where(x => x.IndexOf(f, StringComparison.OrdinalIgnoreCase) >= 0))); break;
            }
            case "recargar": falta(1); if (uno.ToLowerInvariant() != "shaders" && uno.ToLowerInvariant() != "todo") throw new Aviso("Va: recargar shaders   o   recargar todo"); Console.WriteLine(j.Recargar(uno.ToLowerInvariant() == "todo")); break;
            case "juego":
            {
                Console.WriteLine(j.Informe()); if (uno == null || uno.ToLowerInvariant() != "seguir") break;
                string antes = ""; int vistos = -1, serie = -1;
                for (;;)
                {   // cuenta solo lo que cambia: la etapa, y cada renglon nuevo de la historia de la carga
                    Obra.Dormir(400); var d = j.P.JuegoAhora(); if (d == null || Mod.Num(d, "ok") == 0) break;
                    var h = (System.Collections.IList)d["historia"]; int s = (int)Mod.Num(d, "serie"); if (vistos < 0) { vistos = h.Count; serie = s; } if (s != serie || h.Count < vistos) { serie = s; vistos = 0; }
                    for (; vistos < h.Count; vistos++) { var x = (System.Collections.IList)h[vistos]; Console.WriteLine("  " + (Mod.Num(x[0]) / 1000).ToString("0.00", Mod.Inv).PadLeft(6) + " s  " + x[1]); }
                    string c = Juego.CargaTxt(d); if (c != antes) { Console.WriteLine(DateTime.Now.ToString("HH:mm:ss  ") + c); antes = c; }
                }
                break;
            }
            case "menu":
            {
                var v = j.P.Valores(); string t = string.Join(" ", a.Skip(1)); int n = 0; Func<int, int, string> val = (f, c) => v.ContainsKey(f * 4 + c) ? v[f * 4 + c].ToString("0.####", Mod.Inv) : "?";
                foreach (var k in j.P.Menu().Where(x => x.Dice(t)))
                {
                    n++; Console.WriteLine(k + (k.N < 0 ? "" : "   [interruptor " + "xyzw"[k.C] + k.N + " = " + val(k.N, k.C) + "]"));
                    foreach (var q in k.Perillas)
                        Console.WriteLine("    " + ("xyzw"[q.C] + q.N.ToString()).PadRight(6) + q.Etiqueta + " = " + val(q.N, q.C) + (q.Opciones != null ? "   (" + string.Join(", ", q.Opciones.Select((o, i) => q.Valores[i].ToString("0.####", Mod.Inv) + " " + o)) + ")" : "   (de " + q.Lo.ToString("0.####", Mod.Inv) + " a " + q.Hi.ToString("0.####", Mod.Inv) + ")"));
                }
                Console.WriteLine(n == 0 ? "Ninguna tarjeta del menu dice \"" + t + "\"." : n + " tarjetas."); break;
            }
            case "telon": falta(1); if (uno.ToLowerInvariant() == "no") { j.TelonFuera(); Console.WriteLine("Pantalla de carga sacada."); } else Console.WriteLine(j.Telon(string.Join(" ", a.Skip(1))) ? "Pantalla de carga puesta (se va sola a los 40 segundos)." : "No se puso: la DLL instalada no trae la pantalla de carga, o el juego esta en un modo online."); break;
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
            case "soltar": { j.Soltar(); string c = ""; try { c = j.SoltarCarga(); } catch (WebException) { } Console.WriteLine("Pedido y mando soltados." + (c == "" ? "" : " " + c)); break; }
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
        int t = j.Temperatura(); string haciendo = "";
        try { var q = j.P.JuegoAhora(); if (q != null && Mod.Num(q, "ok") != 0) { string pl = Juego.PlacaTxt(q, false); haciendo = "\r\nJuego: " + Juego.CargaTxt(q) + (pl == "" ? "" : ". " + pl); } } catch (WebException) { } catch (IOException) { }
        return s + haciendo + "\r\nEscena: " + Mod.Txt(d, "escena") + ". Partido: " + j.Partido() + ".\r\nPlaca: " + Mod.Placa(d) + (t > 0 ? ", " + t + " grados" : "") + ". Shaders fallidos: " + Mod.Txt(d, "shaders_fallidos") + "." +
            (Mod.Num(d, "menu") != 0 ? "\r\nEl menu del mod esta abierto." : "") + (d.ContainsKey("error_shader") && d["error_shader"] != "" ? "\r\nERROR DE SHADER: " + d["error_shader"] : "");
    }
}

// Una vista de texto en su propia ventana: se actualiza (F5, o sola), se filtra por texto (Ctrl+F) y se cierra con Esc. Lee en otro hilo
class VistaTexto : Form
{
    readonly TextBox txt = new TextBox(), filtro = new TextBox(); readonly CheckBox sola = new CheckBox(); readonly Func<string> leer; string todo = "Leyendo..."; bool leyendo; readonly string titulo;
    readonly System.Windows.Forms.Timer reloj = new System.Windows.Forms.Timer { Interval = 2500 };
    public string Contenido { get { return txt.Text; } }
    public VistaTexto(string titulo, Func<string> leer, bool puedeSola)
    {
        this.leer = leer; this.titulo = titulo; Text = "Estudio - " + titulo; ClientSize = new Size(1000, 640); Font = new Font("Segoe UI", 9.5f); KeyPreview = true; StartPosition = FormStartPosition.CenterParent;
        var arriba = new Panel { Dock = DockStyle.Top, Height = 34 };
        var act = new Button { Text = "Actualizar (F5)", Left = 6, Top = 4, Width = 130, Height = 26 }; act.Click += (s, e) => Leer(); arriba.Controls.Add(act);
        arriba.Controls.Add(new Label { Text = "Solo los renglones que digan:", Left = 146, Top = 9, Width = 182 }); filtro.SetBounds(330, 5, 240, 24); arriba.Controls.Add(filtro);
        sola.Text = "Actualizar sola"; sola.SetBounds(584, 6, 150, 22); sola.Visible = puedeSola; arriba.Controls.Add(sola);
        txt.Dock = DockStyle.Fill; txt.Multiline = true; txt.ReadOnly = true; txt.ScrollBars = ScrollBars.Both; txt.WordWrap = false; txt.Font = new Font("Consolas", 9.5f); txt.BackColor = Color.White; txt.MaxLength = 0;
        Controls.Add(txt); Controls.Add(arriba);
        filtro.TextChanged += (s, e) => Mostrar(); reloj.Tick += (s, e) => { if (sola.Checked) Leer(); }; reloj.Start();
        KeyDown += (s, e) => { if (e.KeyCode == Keys.F5) { Leer(); e.Handled = true; } else if (e.KeyCode == Keys.Escape) Close(); else if (e.Control && e.KeyCode == Keys.F) { filtro.Focus(); filtro.SelectAll(); e.Handled = true; } };
        Shown += (s, e) => { Mostrar(); Leer(); }; FormClosed += (s, e) => reloj.Stop();
    }
    void Leer()
    {
        if (leyendo) return; leyendo = true; Text = "Estudio - " + titulo + "  (leyendo...)";
        ThreadPool.QueueUserWorkItem(_ =>
        {
            string t;
            try { t = leer(); } catch (Aviso e) { t = e.Message; } catch (WebException e) { t = "El juego no contesta (" + e.Message + ")."; } catch (Exception e) { t = "No se pudo leer: " + e.Message; }
            try { BeginInvoke((Action)(() => { todo = t; Mostrar(); leyendo = false; Text = "Estudio - " + titulo + "  (" + DateTime.Now.ToString("HH:mm:ss") + ")"; })); } catch (InvalidOperationException) { leyendo = false; }
        });
    }
    void Mostrar()
    {
        string f = filtro.Text.Trim(); var l = todo.Replace("\r\n", "\n").Split('\n');
        txt.Text = string.Join("\r\n", f == "" ? l : l.Where(x => x.IndexOf(f, StringComparison.OrdinalIgnoreCase) >= 0).ToArray());
    }
}

// Las etapas de la carga del partido y las partes del estadio, con teclado y mouse: F6 de a una, F7 sigue, F8 suelta; las partes, con un clic o con
// la barra espaciadora. Todo pedido al juego va por un solo hilo, en orden. Al cerrar la ventana vuelve el estadio completo
class VentanaEtapas : Form
{
    readonly Juego j; readonly Label estado = new Label(); readonly ComboBox donde = new ComboBox(); readonly CheckedListBox partes = new CheckedListBox(); readonly TextBox historia = new TextBox();
    readonly System.Windows.Forms.Timer reloj = new System.Windows.Forms.Timer { Interval = 700 }; readonly object uno = new object(); bool leyendo, armando, apague; List<Juego.ParteEstadio> ahora = new List<Juego.ParteEstadio>();
    public string Resumen { get { return estado.Text + " | " + string.Join(", ", ahora.Where(x => x.Hay).Select(x => x.Key + (x.Ver ? "" : " APAGADA"))); } }
    public VentanaEtapas(Juego j)
    {
        this.j = j; Text = "Estudio - etapas de la carga y partes del estadio"; ClientSize = new Size(760, 560); Font = new Font("Segoe UI", 9.5f); KeyPreview = true; StartPosition = FormStartPosition.CenterParent;
        estado.SetBounds(10, 10, 740, 40); estado.Font = new Font("Segoe UI", 10.5f, FontStyle.Bold); estado.Text = "Leyendo..."; Controls.Add(estado);
        Func<string, int, int, int, Action, Button> boton = (t, x, y, w, f) => { var b = new Button { Text = t, Left = x, Top = y, Width = w, Height = 30 }; b.Click += (s, e) => f(); Controls.Add(b); return b; };
        Controls.Add(new Label { Text = "Frenar la proxima carga en:", Left = 10, Top = 61, Width = 180 }); donde.SetBounds(192, 57, 400, 26); donde.DropDownStyle = ComboBoxStyle.DropDownList;
        foreach (var f in Juego.Frenos) donde.Items.Add(f[0] + "  (" + f[3] + ")"); donde.SelectedIndex = Array.FindIndex(Juego.Frenos, f => f[0] == "estadio_solo"); Controls.Add(donde);
        Action deAUna = () => Hacer(() => j.Frenar("de_a_una", 600)), seguir = () => Hacer(() => j.SeguirCarga()), soltar = () => Hacer(() => j.Frenar("no", 600));
        boton("Frenar ahi", 598, 55, 150, () => { string n = Juego.Frenos[donde.SelectedIndex][0]; Hacer(() => j.Frenar(n, 600)); });
        boton("De a una etapa (F6)", 10, 92, 180, deAUna); boton("Seguir (F7)", 196, 92, 130, seguir); boton("Soltar la carga (F8)", 332, 92, 170, soltar);
        Controls.Add(new Label { Text = "Partes del estadio (clic o barra espaciadora):", Left = 10, Top = 134, Width = 330 });
        partes.SetBounds(10, 158, 340, 350); partes.CheckOnClick = true; partes.IntegralHeight = false; Controls.Add(partes);
        boton("Estadio completo", 10, 516, 160, () => Hacer(() => j.Estadio("todas", true)));
        Controls.Add(new Label { Text = "La ultima carga, paso a paso:", Left = 362, Top = 134, Width = 300 });
        historia.SetBounds(362, 158, 388, 388); historia.Multiline = true; historia.ReadOnly = true; historia.ScrollBars = ScrollBars.Both; historia.WordWrap = false; historia.BackColor = Color.White; historia.Font = new Font("Consolas", 9f); Controls.Add(historia);
        partes.ItemCheck += (s, e) => { if (armando || e.Index >= ahora.Count) return; var p = ahora[e.Index]; bool ver = e.NewValue == CheckState.Checked; if (!p.Hay) { e.NewValue = e.CurrentValue; return; } if (!ver) apague = true; Hacer(() => j.Estadio(p.Key, ver, 3600)); };
        KeyDown += (s, e) => { if (e.KeyCode == Keys.F6) deAUna(); else if (e.KeyCode == Keys.F7) seguir(); else if (e.KeyCode == Keys.F8) soltar(); else if (e.KeyCode == Keys.Escape) Close(); else return; e.Handled = true; };
        reloj.Tick += (s, e) => Leer(); Shown += (s, e) => { Leer(); reloj.Start(); };
        FormClosed += (s, e) => { reloj.Stop(); if (apague) ThreadPool.QueueUserWorkItem(_ => { lock (uno) { try { j.Estadio("todas", true); } catch (Exception) { } } }); };   // si el juego no contesta, el mod las devuelve solo al vencer
    }
    public void ApagarPrimera() { int i = ahora.FindIndex(x => x.Hay); if (i >= 0) partes.SetItemChecked(i, false); }
    void Hacer(Func<string> f)
    {
        ThreadPool.QueueUserWorkItem(_ =>
        {
            string t; lock (uno) { try { t = f(); } catch (Aviso e) { t = e.Message; } catch (WebException) { t = "El juego no contesta."; } catch (Exception e) { t = "No se pudo: " + e.Message; } }
            try { BeginInvoke((Action)(() => { Obra.Decir(t); estado.Text = t; Leer(); })); } catch (InvalidOperationException) { }
        });
    }
    void Leer()
    {
        if (leyendo) return; leyendo = true;
        ThreadPool.QueueUserWorkItem(_ =>
        {
            string t = null, h = ""; List<Juego.ParteEstadio> l = null;
            lock (uno) try
                {
                    var d = j.P.Etapas(); if (d == null) t = "La DLL instalada todavia no trae esto (falta la DLL nueva)."; else { t = Juego.EtapasTxt(d); l = Juego.Partes(d); }
                    var q = j.P.JuegoAhora(); if (q != null && Mod.Num(q, "ok") > 0) { t += "\r\n" + Juego.CargaTxt(q); h = string.Join("\r\n", ((System.Collections.IList)q["historia"]).Cast<System.Collections.IList>().Select(x => (Mod.Num(x[0]) / 1000).ToString("0.00", Mod.Inv).PadLeft(6) + " s  " + x[1])); }
                }
                catch (WebException) { t = "El juego no contesta."; } catch (Exception e) { t = "No se pudo leer: " + e.Message; }
            try { BeginInvoke((Action)(() => { leyendo = false; estado.Text = t; if (historia.Text != h) { historia.Text = h; historia.SelectionStart = h.Length; historia.ScrollToCaret(); } Partes(l); })); } catch (InvalidOperationException) { leyendo = false; }
        });
    }
    void Partes(List<Juego.ParteEstadio> l)
    {
        if (l == null) return; armando = true;
        try
        {
            if (partes.Items.Count != l.Count) { partes.Items.Clear(); foreach (var p in l) partes.Items.Add(""); }
            for (int i = 0; i < l.Count; i++)
            {
                string t = l[i].Key + "  (" + l[i].Que + ")" + (l[i].Hay ? "" : "  no cargada"); if ((string)partes.Items[i] != t) partes.Items[i] = t;
                bool v = l[i].Hay && l[i].Ver; if (partes.GetItemChecked(i) != v) partes.SetItemChecked(i, v);
            }
            ahora = l;
        }
        finally { armando = false; }
    }
}

class Ventana : Form
{
    readonly Juego j; readonly ListBox escenas = new ListBox(), pruebas = new ListBox(); readonly TextBox registro = new TextBox(), camino = new TextBox(); readonly PictureBox foto = new PictureBox(); readonly CheckBox vivo = new CheckBox(); volatile bool enVivo; readonly Label estado = new Label();
    readonly List<Button> botones = new List<Button>(); readonly HashSet<Button> cierran = new HashSet<Button>(); readonly Button parar; readonly System.Windows.Forms.Timer reloj = new System.Windows.Forms.Timer(); Thread obra; volatile bool mirando; bool cerrando; int sinMirar;

    public Ventana(Juego juego, bool probar)
    {
        j = juego; Text = "Estudio: el PES real como motor de render"; ClientSize = new Size(1500, 780); MinimumSize = new Size(1180, 620); Font = new Font("Segoe UI", 9.5f);
        var izq = new Panel { Dock = DockStyle.Left, Width = 250, Padding = new Padding(8) }; int y = 8;
        Func<string, Control> titulo = t => { var l = new Label { Text = t, Left = 8, Top = y, Width = 230, Height = 18, Font = new Font(Font, FontStyle.Bold) }; izq.Controls.Add(l); y += 20; return l; };
        Func<string, Action, Button> boton = (t, f) =>
        {
            var b = new Button { Text = t, Left = 8, Top = y, Width = 230, Height = 28 }; b.Click += (s, e) => Hacer(f, cierran.Contains(b)); izq.Controls.Add(b); botones.Add(b); y += 32; return b;
        };
        titulo("Escenas"); escenas.SetBounds(8, y, 230, 110); izq.Controls.Add(escenas); y += 114;
        boton("Llevar el juego a esta escena", () => { j.Escena(Elegido(escenas, "una escena")); Mostrar(j.P.Foto("escena")); });
        y += 6; titulo("Listas de pruebas"); pruebas.SetBounds(8, y, 230, 130); izq.Controls.Add(pruebas); y += 134;
        // la escena elegida en la lista de arriba da la camara y la pausa (no se vuelve a cargar: se prueba donde este el juego)
        cierran.Add(boton("Probar esta lista aca", () => { string es = null; Invoke((Action)(() => es = escenas.SelectedItem as string)); string d = new Corrida(j).Correr(Elegido(pruebas, "una lista"), es == null ? null : new Ini(j.En("escenas", es))); Mostrar(File.ReadAllBytes(Path.Combine(d, "hoja_1.jpg"))); Process.Start(Path.Combine(d, "index.html")); }));
        boton("Foto del juego ahora", () => Mostrar(j.P.Foto("foto")));
        // tomas fijas: el nombre se escribe en el cuadro de abajo (el mismo del camino)
        cierran.Add(boton("Guardar esta vista como toma fija", () => new Corrida(j).Tomas(new List<string> { Texto(camino) }, true, CamaraElegida())));
        cierran.Add(boton("Comparar con las tomas fijas", () => { new Corrida(j).Tomas(Corrida.ListaTomas(j.Dir).ToList(), false, null); Process.Start(Path.Combine(Path.Combine(j.Dir, "tomas"), "index.html")); }));
        boton("Abrir la carpeta de resultados", () => { string d = Path.Combine(j.Dir, "resultados"); Directory.CreateDirectory(d); Process.Start(d); });
        boton("Revisar que esta puesto y que falta", () => { foreach (var l in j.Revisar()) Obra.Decir(l); });
        boton("Que esta haciendo el juego", () => Obra.Decir(j.Informe().Replace("\r\n", "\r\n          ")));
        y += 6; titulo("Nombre (camino nuevo o toma fija)"); camino.SetBounds(8, y, 230, 24); camino.Text = "nombre_del_camino"; izq.Controls.Add(camino); y += 28;
        boton("1. Empezar a anotar mis botones", () => { j.Grabar(true); Obra.Decir("Anotando. Anda con tu mando hasta la escena y toca el boton 2."); });
        boton("2. Guardar: esta pantalla es la escena", () => Obra.Decir("Camino guardado: " + j.GuardarCamino(camino.Text.Trim())));
        vivo.SetBounds(8, y, 230, 22); vivo.Text = "Imagen en vivo (una foto cada 2 segundos)"; vivo.CheckedChanged += (s, e) => enVivo = vivo.Checked; izq.Controls.Add(vivo); y += 26; izq.AutoScroll = true;
        y += 6; parar = new Button { Text = "PARAR", Left = 8, Top = y, Width = 230, Height = 32, Enabled = false, BackColor = Color.MistyRose }; parar.Click += (s, e) => { Obra.Parar = true; }; izq.Controls.Add(parar);
        estado.Dock = DockStyle.Top; estado.Height = 80; estado.Padding = new Padding(8, 6, 8, 0); estado.Text = "Mirando el juego...";
        registro.Dock = DockStyle.Bottom; registro.Height = 170; registro.Multiline = true; registro.ReadOnly = true; registro.ScrollBars = ScrollBars.Vertical; registro.BackColor = Color.White;
        foto.Dock = DockStyle.Fill; foto.SizeMode = PictureBoxSizeMode.Zoom; foto.BackColor = Color.FromArgb(20, 20, 20);
        ArmarVivo();
        Controls.Add(foto); Controls.Add(registro); Controls.Add(estado); Controls.Add(izq); Controls.Add(der);
        Obra.Decir = t => { try { BeginInvoke((Action)(() => registro.AppendText(DateTime.Now.ToString("HH:mm:ss  ") + t + "\r\n"))); } catch (InvalidOperationException) { } };
        Load += (s, e) =>
        {
            Listar(); string[] ar = Environment.GetCommandLineArgs();
            if (probar && ar.Length > 3 && ar[3] == "vivo") new Thread(ProbarVivo) { IsBackground = true }.Start();
            else if (probar) { var t = new System.Windows.Forms.Timer { Interval = 1500 }; t.Tick += (s2, e2) => Close(); t.Start(); }
        };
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
            reloj.Stop(); envio.Stop();
            // los cambios en vivo vuelven a como estaban antes de cerrar (y si esto falla, el mod los devuelve solo a los 30 segundos)
            try { if (Monitor.TryEnter(candadoVivo, 4000)) { try { CerrarSesion(null); } finally { Monitor.Exit(candadoVivo); } } } catch (Exception) { }
            try { j.Soltar(); } catch (Exception) { }
            try { j.SoltarCarga(); } catch (Exception) { }   // una carga frenada no queda esperando a nadie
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
                    t = Programa.Estado(j); bool ajena = false;
                    if (trabajando) j.Latido();
                    else if (sesion)
                    {   // los cambios en vivo son una prueba NUESTRA: leer el estado la mantiene viva. Si el mod la cerro solo (o se cerro el juego), se dice
                        if (Monitor.TryEnter(candadoVivo))
                        {
                            try { if (sesion && !j.PruebaAbierta()) { sesion = originalMio = pausaMia = false; Obra.Decir("Los cambios en vivo se cerraron solos (el juego se cerro o paso 30 segundos sin contacto): todo volvio a como estaba."); RefrescarVivo(); } }
                            finally { Monitor.Exit(candadoVivo); }
                        }
                    }
                    else if (j.PruebaAbierta()) { sinMirar = 20; ajena = true; }
                    if (!trabajando && !menuLeido && j.P.Vive())
                    {   // el menu del mod se lee una vez, cuando el juego contesta
                        try { var m = j.P.Menu(); menuLeido = true; BeginInvoke((Action)(() => { menu = m; ListarTarjetas(); })); } catch (Aviso) { } catch (WebException) { } catch (IOException) { } catch (InvalidOperationException) { }
                    }
                    // imagen en vivo: solo cuando este programa no esta trabajando y no hay una prueba de otro abierta (la foto la saca el mod: no roba el foco)
                    if (!trabajando && !ajena && enVivo && j.P.Vive())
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
    // ---------------------------------------------------------------- MENU EN VIVO (01/01/2027)
    // Agustin: "llenalo de funciones para vos y para mi que yo pueda ver el menu en tiempo real para renderizar o hacer cambios y para que vos lo uses".
    // Arriba: arrancar un partido a eleccion. Al medio: render (imagen original, pausa). Abajo: el menu del mod entero, tarjeta por tarjeta, con sus
    // perillas. Lo que se toca va dentro de una "prueba" del mod: se ve al instante en el juego, NO se guarda, y vuelve solo al cerrar los cambios, al
    // cerrar la ventana, al correr una lista o una toma, o a los 30 segundos si este programa se muere. Claude usa lo mismo por ordenes ("menu", "partido").
    readonly Panel der = new Panel { Dock = DockStyle.Right, Width = 340 }, perillas = new Panel { AutoScroll = true, BorderStyle = BorderStyle.FixedSingle };
    readonly ListBox tarjetas = new ListBox(); readonly TextBox buscar = new TextBox(), pdLocal = new TextBox(), pdVisita = new TextBox(), pdEstadio = new TextBox();
    readonly ComboBox pdHora = new ComboBox(), pdClima = new ComboBox(), pdEstacion = new ComboBox(), pdJuega = new ComboBox(); readonly CheckBox original = new CheckBox(), pausa = new CheckBox(); readonly Label sesionTxt = new Label();
    readonly ToolTip ayuda = new ToolTip(); readonly System.Windows.Forms.Timer envio = new System.Windows.Forms.Timer { Interval = 120 }; Button guardarVivo, devolverVivo, vistaUno, etapasBtn; VistaTexto ultimaVista; VentanaEtapas ultimaEtapas;
    List<Tarjeta> menu = new List<Tarjeta>(); Dictionary<int, float> vivos = new Dictionary<int, float>(), antesVivo; readonly Dictionary<int, float> pendientes = new Dictionary<int, float>();
    readonly object candadoVivo = new object(); volatile bool sesion, originalMio, pausaMia, menuLeido; volatile int tandaVivo; bool armando;
    const string ComoVenga = "(como venga)";

    void ArmarVivo()
    {
        int y = 8; const int W = 322;
        Action<string> titulo = t => { der.Controls.Add(new Label { Text = t, Left = 8, Top = y, Width = W, Height = 18, Font = new Font(Font, FontStyle.Bold) }); y += 20; };
        Action<string, int, int, Control> campo = (t, x, w, c) => { der.Controls.Add(new Label { Text = t, Left = x, Top = y + 4, Width = 52, Height = 18 }); c.SetBounds(x + 52, y, w - 58, 24); der.Controls.Add(c); };
        Action<ComboBox, string[]> lista = (c, o) => { c.DropDownStyle = ComboBoxStyle.DropDownList; c.Items.AddRange(o); c.SelectedIndex = 0; };
        Func<string, int, int, Button> chico = (t, x, w) => { var b = new Button { Text = t, Left = x, Top = y, Width = w, Height = 28 }; der.Controls.Add(b); return b; };
        titulo("Partido directo (sin pasar por los menus)");
        campo("Local", 8, 108, pdLocal); campo("Visita", 116, 108, pdVisita); campo("Estadio", 224, 106, pdEstadio); y += 28;
        lista(pdHora, new[] { ComoVenga, "dia", "noche" }); lista(pdClima, new[] { ComoVenga, "sol", "lluvia", "nieve" }); lista(pdEstacion, new[] { ComoVenga, "verano", "invierno" }); lista(pdJuega, new[] { "local", "visita", "nadie" });
        campo("Hora", 8, 162, pdHora); campo("Clima", 170, 160, pdClima); y += 28; campo("Epoca", 8, 162, pdEstacion); campo("Juega", 170, 160, pdJuega); y += 28;
        var arrancar = chico("Arrancar partido", 8, 104); var irse = chico("Salir", 116, 50); var listar = chico("Equipos", 170, 60); etapasBtn = chico("Etapas y estadio", 234, 96); y += 34;
        ayuda.SetToolTip(etapasBtn, "Frenar la carga por etapas, ver el estadio solo, y prender o apagar sus partes");
        etapasBtn.Click += (s, e) => { var v = new VentanaEtapas(j); ultimaEtapas = v; v.Show(this); }; botones.Add(arrancar); botones.Add(irse); botones.Add(listar);
        irse.Click += (s, e) => Hacer(() => j.Salir()); ayuda.SetToolTip(irse, "Pausa el partido y vuelve al menu principal"); ayuda.SetToolTip(pdEstadio, "Vacio = el del equipo local");
        arrancar.Click += (s, e) =>
        {   // lo elegido se lee aca (hilo de la ventana); se revisa y se trabaja en el hilo del trabajo, que es el que sabe contar los errores
            string l = pdLocal.Text.Trim(), v = pdVisita.Text.Trim(), es = pdEstadio.Text.Trim(), h = (string)pdHora.SelectedItem, c = (string)pdClima.SelectedItem, ep = (string)pdEstacion.SelectedItem, jg = (string)pdJuega.SelectedItem;
            Hacer(() =>
            {
                uint a, b; if (!uint.TryParse(l, out a) || !uint.TryParse(v, out b) || a == 0 || b == 0) throw new Aviso("Escribi los numeros de los dos equipos (\"Ver los equipos\" los lista).");
                var ini = new Ini(); ini.Agregar("titulo", "Partido " + a + " contra " + b); ini.Agregar("partido", a + " " + b + " juega=" + jg);
                if (es != "") ini.Agregar("estadio", es); if (h != ComoVenga) ini.Agregar("hora", h); if (c != ComoVenga) ini.Agregar("clima", c); if (ep != ComoVenga) ini.Agregar("estacion", ep);
                j.Escena(ini, "partido"); Mostrar(j.P.Foto("partido"));
            });
        };
        listar.Click += (s, e) => Hacer(() => Obra.Decir(j.Equipos()));
        y += 4; titulo("Render en vivo (no se guarda: vuelve solo)");
        original.SetBounds(8, y, W, 22); original.Text = "Imagen original del juego (mod apagado)"; der.Controls.Add(original); y += 24;
        pausa.SetBounds(8, y, W, 22); pausa.Text = "Pausa (dentro de una repeticion)"; der.Controls.Add(pausa); y += 24;
        original.CheckedChanged += (s, e) => { if (armando) return; bool on = original.Checked; EnVivo(() => Original(on), true); };
        pausa.CheckedChanged += (s, e) => { if (armando) return; bool on = pausa.Checked; EnVivo(() => Pausa(on), true); };
        devolverVivo = chico("Devolver todo", 8, 120); guardarVivo = chico("Guardar como lista", 132, 198); y += 32;
        devolverVivo.Click += (s, e) => EnVivo(() => CerrarSesion("Cambios en vivo cerrados: todo volvio a como estaba."), true);
        guardarVivo.Click += (s, e) => EnVivo(GuardarVivo, false);
        sesionTxt.SetBounds(8, y, W, 18); sesionTxt.Text = "Sin cambios en vivo."; der.Controls.Add(sesionTxt); y += 24;
        titulo("Vistas (ventanas aparte: F5 actualiza, Ctrl+F filtra)");
        for (int i = 0; i < Juego.Vistas.Length; i++)
        {
            string cual = Juego.Vistas[i][0], que = Juego.Vistas[i][1]; var b = chico(char.ToUpper(cual[0]) + cual.Substring(1), 8 + i * 65, 62); b.Height = 26; ayuda.SetToolTip(b, que); if (i == 0) vistaUno = b;
            // el costo por shader prende el medidor dentro de una prueba: de a uno con los cambios en vivo, y nunca con un trabajo en marcha
            b.Click += (s, e) => { var v = new VistaTexto(que, () => { if (cual != "costo") return j.Vista(cual); if (obra != null && obra.IsAlive) throw new Aviso("Hay un trabajo en marcha: el costo por shader se mide despues."); lock (candadoVivo) return j.Vista(cual, sesion); }, cual != "costo"); ultimaVista = v; v.Show(this); };
        }
        y += 30;
        var rs = chico("Recargar shaders", 8, 158); var rt = chico("Recargar todo", 170, 160); y += 34; botones.Add(rs); botones.Add(rt);
        rs.Click += (s, e) => Hacer(() => Obra.Decir(j.Recargar(false))); rt.Click += (s, e) => Hacer(() => Obra.Decir(j.Recargar(true)), true);
        titulo("Menu del mod en vivo");
        der.Controls.Add(new Label { Text = "Buscar", Left = 8, Top = y + 4, Width = 52, Height = 18 }); buscar.SetBounds(60, y, 176, 24); der.Controls.Add(buscar); var releer = chico("Releer", 242, 88); releer.Height = 24; y += 28;
        buscar.TextChanged += (s, e) => ListarTarjetas(); releer.Click += (s, e) => { menuLeido = false; Obra.Decir("Releo el menu del mod en la proxima mirada (2 segundos)."); };
        tarjetas.SetBounds(8, y, W, 116); tarjetas.Anchor = AnchorStyles.Top | AnchorStyles.Left; der.Controls.Add(tarjetas); y += 120;
        tarjetas.SelectedIndexChanged += (s, e) => LeerYMostrar();
        perillas.SetBounds(8, y, W, Math.Max(120, ClientSize.Height - y - 10)); perillas.Anchor = AnchorStyles.Top | AnchorStyles.Bottom | AnchorStyles.Left; der.Controls.Add(perillas);
        perillas.Controls.Add(new Label { Text = "Con el juego abierto aparecen aca las tarjetas del menu del mod. Elegi una y move sus perillas: el juego cambia al instante.", Left = 6, Top = 6, Width = W - 30, Height = 60 });
        envio.Tick += (s, e) =>
        {
            List<Fila> fs; int tanda; lock (pendientes) { if (pendientes.Count == 0) return; fs = pendientes.Select(x => new Fila { N = x.Key / 4, C = x.Key % 4, V = x.Value }).ToList(); pendientes.Clear(); tanda = tandaVivo; }
            // si mientras este envio esperaba su turno se devolvio todo o arranco un trabajo, ya no se manda (volveria a abrir lo que se acaba de cerrar)
            EnVivo(() => { if (tanda != tandaVivo || (obra != null && obra.IsAlive)) { RefrescarVivo(true); return; } AbrirSesion(); j.P.Poner(fs); }, true);
        };
        envio.Start();
    }
    void ListarTarjetas()
    {
        string f = buscar.Text.Trim(); object antes = tarjetas.SelectedItem; armando = true;
        tarjetas.BeginUpdate(); tarjetas.Items.Clear(); tarjetas.Items.AddRange(menu.Where(x => x.Dice(f)).Cast<object>().ToArray()); tarjetas.EndUpdate();
        if (antes != null && tarjetas.Items.Contains(antes)) tarjetas.SelectedItem = antes; armando = false;
    }
    // Un pedido al juego desde el menu en vivo: en otro hilo (la ventana nunca queda dura), de a uno, y contando lo que falle.
    // cambia = toca el juego: no se hace con un trabajo en marcha, y si falla los controles vuelven a mostrar lo que de verdad esta puesto
    void EnVivo(Action f, bool cambia)
    {
        if (cambia && obra != null && obra.IsAlive) { Obra.Decir("Hay un trabajo en marcha: los cambios en vivo esperan a que termine."); RefrescarVivo(); return; }
        ThreadPool.QueueUserWorkItem(_ =>
        {
            lock (candadoVivo)
            {
                try { f(); }
                catch (Aviso e) { Obra.Decir(e.Message); if (cambia) RefrescarVivo(); }
                catch (WebException e) { Obra.Decir("El juego no contesta (" + e.Message + ")."); if (cambia) RefrescarVivo(); }
                catch (IOException e) { Obra.Decir("El juego no contesta (" + e.Message + ")."); if (cambia) RefrescarVivo(); }
                catch (Exception e) { Obra.Decir("ERROR del programa: " + e); }
            }
        });
    }
    // (hilo de EnVivo) abre la prueba del mod una sola vez; desde ahi el mod anota cada valor tocado y lo devuelve al cerrar
    void AbrirSesion()
    {
        // Con la sesion ya abierta la prueba se pide IGUAL (si sigue abierta no cambia nada): si el mod la cerro solo (el juego se reinicio, paso el
        // tiempo) un valor mandado sin prueba quedaria puesto para siempre. Asi nunca sale un cambio fuera de una prueba
        if (sesion) { j.P.Pedir("/api/prueba?on=1", ""); return; }
        j.NoOnline(); if (j.PruebaAbierta()) throw new Aviso("El mod tiene una prueba abierta de otro programa: los cambios en vivo esperan a que termine.");
        antesVivo = j.P.Valores(); j.P.Pedir("/api/prueba?on=1", ""); sesion = true;
        Obra.Decir("Cambios en vivo abiertos: lo que toques se ve en el juego al instante y NO se guarda. Vuelve todo con \"Devolver todo\", al cerrar la ventana o al correr una lista."); RefrescarVivo(false);
    }
    // (con candadoVivo tomado) devuelve todo: imagen original, pausa y valores. porque = null: sin contar nada (la ventana se cierra)
    void CerrarSesion(string porque)
    {
        if (!sesion) return;
        Action<Action> intento = a => { try { a(); } catch (WebException) { } catch (IOException) { } catch (Aviso) { } };
        if (originalMio) intento(() => j.P.Pedir("/api/bypass?on=0", ""));
        if (pausaMia) intento(() => j.P.Pedir("/api/pausa?on=0", ""));
        bool cerrada = false;
        for (int i = 0; i < 3 && !cerrada; i++) { try { j.P.Pedir("/api/prueba?on=0", ""); cerrada = true; } catch (WebException) { Thread.Sleep(300); } catch (IOException) { Thread.Sleep(300); } }
        sesion = originalMio = pausaMia = false; lock (pendientes) { pendientes.Clear(); tandaVivo++; }
        if (porque != null) { Obra.Decir(cerrada ? porque : "El juego no contesto al cerrar los cambios en vivo: el mod los devuelve solo en 30 segundos."); RefrescarVivo(); }
    }
    // la imagen original se alterna de a una cosa por vez y nunca con la placa al tope (regla de la placa del 30/12): antes se miden los cuadros por segundo
    void Original(bool on)
    {
        AbrirSesion();
        if (on)
        {
            var d0 = j.P.Datos(); Thread.Sleep(700); var d1 = j.P.Datos(); double f = (Mod.Num(d1, "cuadro") - Mod.Num(d0, "cuadro")) / Math.Max(1e-3, Mod.Num(d1, "hora") - Mod.Num(d0, "hora")), min = j.FpsMinimo();
            if (f < min) throw new Aviso("El juego va a " + f.ToString("0", Mod.Inv) + " cuadros por segundo (menos de " + min.ToString("0", Mod.Inv) + "): con la placa al tope no se alterna la imagen original.");
        }
        j.P.Pedir("/api/bypass?on=" + (on ? "1" : "0"), ""); originalMio = on;
    }
    void Pausa(bool on)
    {
        AbrirSesion(); var r = j.P.Nuevo("/api/pausa", "on=" + (on ? "1" : "0"), "la pausa de la repeticion");
        if (on && Mod.Num(r, "pausa") == 0) throw new Aviso("El mod no puso la pausa" + (r.ContainsKey("error") ? " (" + r["error"] + ")" : " (hace falta una repeticion abierta)") + ".");
        pausaMia = on;
    }
    // lo cambiado en esta sesion queda como una lista de pruebas: "Probar esta lista aca" saca el antes / despues de todo junto y de cada valor solo
    void GuardarVivo()
    {
        if (!sesion || antesVivo == null) throw new Aviso("No hay cambios en vivo para guardar.");
        var ahora = j.P.Valores(); Func<int, float, string> txt = (k, v) => "xyzw"[k % 4] + (k / 4).ToString() + "=" + v.ToString("R", Mod.Inv);
        var dif = ahora.Where(x => antesVivo.ContainsKey(x.Key) && antesVivo[x.Key] != x.Value).OrderBy(x => x.Key).ToList();
        if (dif.Count == 0) throw new Aviso("No cambiaste ningun valor todavia.");
        string n = "vivo_" + DateTime.Now.ToString("yyyyMMdd_HHmmss"), d = Path.Combine(j.Dir, "pruebas"); Directory.CreateDirectory(d);
        var t = new System.Text.StringBuilder("; Guardado desde el menu en vivo del Estudio el " + DateTime.Now.ToString("dd/MM/yyyy HH:mm") + ". Antes de tocar, esos valores estaban asi:\r\n;   " + string.Join(",", dif.Select(x => txt(x.Key, antesVivo[x.Key]))) + "\r\ncuadros | 40\r\n");
        t.Append("todo_junto | | " + string.Join(",", dif.Select(x => txt(x.Key, x.Value))) + "\r\n");
        if (dif.Count > 1) foreach (var x in dif.Take(24)) t.Append("solo_" + "xyzw"[x.Key % 4] + (x.Key / 4) + " | | " + txt(x.Key, x.Value) + "\r\n");
        File.WriteAllText(Path.Combine(d, n + ".txt"), t.ToString(), new System.Text.UTF8Encoding(false));
        Obra.Decir("Lista guardada: pruebas\\" + n + ".txt (" + dif.Count + (dif.Count == 1 ? " valor" : " valores") + "). Con \"Probar esta lista aca\" saca el antes / despues.");
        try { BeginInvoke((Action)Listar); } catch (InvalidOperationException) { }
    }
    // (cualquier hilo) los controles vuelven a mostrar lo que de verdad esta puesto
    void RefrescarVivo(bool conPerillas = true)
    {
        try
        {
            BeginInvoke((Action)(() =>
            {
                armando = true; original.Checked = originalMio; pausa.Checked = pausaMia; armando = false;
                sesionTxt.Text = sesion ? "CAMBIOS EN VIVO ABIERTOS (no se guardan)" : "Sin cambios en vivo."; sesionTxt.ForeColor = sesion ? Color.Firebrick : SystemColors.ControlText;
                if (conPerillas) LeerYMostrar();
            }));
        }
        catch (InvalidOperationException) { }
    }
    // (hilo de la ventana) lee los valores de ahora y arma las perillas de la tarjeta elegida
    void LeerYMostrar()
    {
        if (armando) return; var t = tarjetas.SelectedItem as Tarjeta; if (t == null) return;
        EnVivo(() => { var v = j.P.Valores(); BeginInvoke((Action)(() => { vivos = v; if (tarjetas.SelectedItem == t) MostrarTarjeta(t); })); }, false);
    }
    void Cambiar(int n, int c, float v) { if (armando) return; vivos[n * 4 + c] = v; lock (pendientes) pendientes[n * 4 + c] = v; }
    void MostrarTarjeta(Tarjeta t)
    {
        armando = true; perillas.SuspendLayout();
        foreach (Control c in perillas.Controls.Cast<Control>().ToArray()) { perillas.Controls.Remove(c); c.Dispose(); }
        int y = 6, w = perillas.ClientSize.Width - 28; Func<int, int, float> val = (n, c) => { float v; return vivos.TryGetValue(n * 4 + c, out v) ? v : 0; };
        if (t.Ayuda != "") { var l = new Label { Text = t.Ayuda, Left = 6, Top = y, Width = w, Height = 44, ForeColor = SystemColors.GrayText }; perillas.Controls.Add(l); ayuda.SetToolTip(l, t.Ayuda); y += 46; }
        if (t.N >= 0)
        {
            var c = new CheckBox { Text = "Prendido   (" + "xyzw"[t.C] + t.N + ")", Left = 6, Top = y, Width = w, Height = 22, Checked = val(t.N, t.C) != 0, Font = new Font(Font, FontStyle.Bold) };
            c.CheckedChanged += (s, e) => Cambiar(t.N, t.C, c.Checked ? 1 : 0); perillas.Controls.Add(c); y += 26;
        }
        foreach (var q0 in t.Perillas)
        {
            var q = q0; float v = val(q.N, q.C);
            var nombre = new Label { Text = q.Etiqueta + "   (" + "xyzw"[q.C] + q.N + ")", Left = 6, Top = y, Width = w - 70, Height = 18 }; perillas.Controls.Add(nombre); if (q.Ayuda != "") ayuda.SetToolTip(nombre, q.Ayuda);
            if (q.Opciones != null)
            {
                y += 18; var cb = new ComboBox { Left = 6, Top = y, Width = w, DropDownStyle = ComboBoxStyle.DropDownList }; cb.Items.AddRange(q.Opciones);
                int cerca = 0; for (int i = 1; i < q.Valores.Length; i++) if (Math.Abs(q.Valores[i] - v) < Math.Abs(q.Valores[cerca] - v)) cerca = i;
                cb.SelectedIndex = cerca; cb.SelectedIndexChanged += (s, e) => { if (cb.SelectedIndex >= 0) Cambiar(q.N, q.C, q.Valores[cb.SelectedIndex]); }; perillas.Controls.Add(cb); y += 30;
            }
            else
            {
                var num = new Label { Text = v.ToString("0.###", Mod.Inv), Left = w - 62, Top = y, Width = 68, Height = 18, TextAlign = ContentAlignment.TopRight }; perillas.Controls.Add(num); y += 18;
                var tb = new TrackBar { Left = 2, Top = y, Width = w + 8, Height = 26, AutoSize = false, Minimum = 0, Maximum = 1000, TickStyle = TickStyle.None, LargeChange = 50, SmallChange = 5 };
                tb.Value = (int)Math.Round(Math.Max(0, Math.Min(1, (v - q.Lo) / (q.Hi - q.Lo))) * 1000);
                tb.ValueChanged += (s, e) => { float nv = (float)(q.Lo + (q.Hi - q.Lo) * tb.Value / 1000.0); num.Text = nv.ToString("0.###", Mod.Inv); Cambiar(q.N, q.C, nv); };
                perillas.Controls.Add(tb); y += 30;
            }
        }
        if (t.N < 0 && t.Perillas.Count == 0) perillas.Controls.Add(new Label { Text = "Esta tarjeta no tiene valores que se puedan mover desde aca.", Left = 6, Top = y, Width = w, Height = 36 });
        perillas.ResumeLayout(); armando = false;
    }
    // (--probar vivo, lo usa prueba.py) hace en la ventana lo que haria una persona: elige una tarjeta, mueve una perilla, cambia el interruptor,
    // pide la imagen original, guarda la lista y cierra. El juego falso anota lo que le llego
    void ProbarVivo()
    {
        Action<Action> ui = a => { try { Invoke(a); } catch (InvalidOperationException) { } }; Action<int> esperar = ms => Thread.Sleep(ms);
        for (int i = 0; i < 80 && menu.Count == 0; i++) esperar(100);
        ui(() => { if (tarjetas.Items.Count > 0) tarjetas.SelectedIndex = 0; }); esperar(900);
        ui(() => { foreach (var tb in perillas.Controls.OfType<TrackBar>().Take(1)) tb.Value = tb.Maximum; foreach (var c in perillas.Controls.OfType<CheckBox>().Take(1)) c.Checked = !c.Checked; foreach (var cb in perillas.Controls.OfType<ComboBox>().Take(1)) cb.SelectedIndex = cb.Items.Count - 1; });
        esperar(900); ui(() => original.Checked = true); esperar(1800); ui(() => guardarVivo.PerformClick()); esperar(900);
        ui(() => vistaUno.PerformClick()); esperar(1500); ui(() => { if (ultimaVista != null) { Console.WriteLine("VISTA: " + ultimaVista.Contenido.Replace("\r\n", " | ")); ultimaVista.Close(); } });
        ui(() => etapasBtn.PerformClick()); esperar(1500); ui(() => ultimaEtapas.ApagarPrimera()); esperar(1200); ui(() => Console.WriteLine("ETAPAS: " + ultimaEtapas.Resumen)); ui(() => ultimaEtapas.Close()); esperar(600);
        ui(() => { buscar.Text = "zzzz no hay"; }); esperar(200); ui(Close);
    }
    // cada boton trabaja en otro hilo, de a uno por vez, y siempre termina contando que paso
    void Hacer(Action f, bool cierraVivo = false)
    {
        if (obra != null && obra.IsAlive) return;
        foreach (var b in botones) b.Enabled = false; parar.Enabled = true; Obra.Parar = false; vivo.Checked = false;   // la imagen en vivo se apaga al trabajar: asi no pisa la foto del resultado
        obra = new Thread(() =>
        {
            try
            {
                // las listas y las tomas abren su propia prueba en el mod y al cerrarla vuelve TODO: los cambios en vivo se cierran antes, a la vista
                if (cierraVivo) lock (candadoVivo) CerrarSesion("Cambios en vivo cerrados antes de empezar (las listas y las tomas parten de los valores guardados): todo volvio a como estaba.");
                f();
            }
            catch (Aviso e) { Obra.Decir(e.Message); }
            catch (WebException e) { Obra.Decir("El juego no contesta (" + e.Message + ")."); }
            catch (Exception e) { Obra.Decir("ERROR del programa: " + e); }
            try { BeginInvoke((Action)(() => { foreach (var b in botones) b.Enabled = true; parar.Enabled = false; Listar(); })); } catch (InvalidOperationException) { }
        }) { IsBackground = true };
        obra.SetApartmentState(ApartmentState.STA); obra.Start();
    }
}
