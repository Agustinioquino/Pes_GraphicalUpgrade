# -*- coding: utf-8 -*-
# Arma la pagina del menu en MODO JUEGO (pub_juego/): la misma pagina de la vista previa, sin su escena 3D y con los datos pedidos
# al juego por el puente (juego/juego.js). Parte de pub/index.html y menu.js ya armados (armar.py).
# Uso: python3 armar_juego.py   (despues de armar.py)
import json, os, re, shutil
A = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(A, 'pub'); S = os.path.join(A, 'pub_juego')
h = open(os.path.join(P, 'index.html')).read(); m = open(os.path.join(A, 'menu.js')).read()
# --- datos fijos que la vista previa tenia dentro del visor: tonos de piel, tipos de pierna (son opciones del menu, no datos de la base)
def trozo(a, b):
    i = h.index(a); return h[i:h.index(b, i) + len(b)]
pieles = trozo('const PIELES = [', ']];') + '\n'; lab = trozo('const labRGB = ', '}); };\n')
tipos = trozo('  const TIPOS = [', '}]];\n').replace('  const TIPOS', 'const JUEGO_TIPOS', 1)
J = json.load(open(os.path.join(P, 'c', 'jugadores.json')))
datos = '// generado por armar_juego.py\n' + pieles + lab + '\n' + tipos + 'const JUEGO_PN = ' + json.dumps(J['pn'], ensure_ascii=False) + ', JUEGO_APN = ' + json.dumps(J['apn']) + ';\n'
# --- menu.js: los pocos lugares donde la vista previa leia sus propios archivos de jugadores
def rep(a, b):
    global m
    assert m.count(a) == 1, (m.count(a), a[:60]); m = m.replace(a, b)
rep("ARBP[b] = fetch(`c/arbol${b}.json`).then(r => r.json()).then(a => {", "ARBP[b] = Promise.resolve(JUG.arbol).then(a => {")
rep("const con3d = id => { const j = DB().jug[id]; return !!j && (baseI === 1 || !j.db || !!j.db[0]); };", "const con3d = id => !!(JUG.arbol && JUG.arbol.jug[id]);   // en el juego todos los jugadores tienen su modelo")
rep("ESC.init(gl).then(() => JUG.pon(7511))", "ESC.init(gl).then(() => JUG.pon(JUG.inicial()))")
def rept(a, b, n):
    global m
    assert m.count(a) == n, (m.count(a), a[:60]); m = m.replace(a, b)
# los clips de animacion eran para el jugador 3D de la pagina: en el juego la animacion la hace el jugador real
rept(".then(async m => { const b = new Int16Array(await fetch(m.bin).then(r => r.arrayBuffer()));", ".then(async m => { m.clips = {}; const b = new Int16Array(0);", 2)
rep("function ponF3(n, reinicia) { const k = 'f' + n; F3q = k;", "function ponF3(n, reinicia) { return; const k = 'f' + n; F3q = k;")
rep("function guia() {", "function guia() { return;")
# textos y marcas que solo valian para la vista previa (alla solo algunos jugadores tenian modelo 3D)
rep("C3 = n => n ? `<em class=\"c3\">${ico('cubo')}${n}</em>` : ''", "C3 = n => ''")
rep("const T3 = s => s.n3 ? ` ${s.n3} ${s.n3 > 1 ? 'tienen' : 'tiene'} modelo 3D en esta vista previa.` : ' Ninguno tiene modelo 3D en esta vista previa todavía.'", "const T3 = s => ''")
rep("const ORD = ['Modelo 3D y media', 'Media',", "const ORD = ['Media', 'Media, de menor a mayor',")
rep("F = [(a, b) => con3d(b[0]) - con3d(a[0]) || m(a, b), m,", "F = [m, (a, b) => m(b, a),")
rep(", ['cubo', s.n3, 'Con modelo 3D']) + LIN(s, 1)", ") + LIN(s, 1)")
rep(" Tiene su cara, su kit y sus valores. Enter para editarlo.", " Enter para editarlo.")
rep(" En esta vista previa todavía no deforma el cuerpo.", "")
rep(" En esta vista previa el botín 3D sigue siendo el de muestra.", "")
rep(" En la vista previa se ven las manos del juego, sin el modelo del guante.", "")
rep(" Es el valor real del jugador; en la vista previa no se dibuja.", "")
rep(" Es el valor real del jugador; en la vista previa no se dibujan.", "")
rep("'El valor real del jugador. En la vista previa la manga no cambia.'", "'Manga corta, larga o según el clima.'")
rep("'El valor real del jugador. En la vista previa la camiseta no cambia.'", "'Camiseta por fuera o por dentro del short.'")
# tarjetas de Destacados: la foto del jugador es la que trae el juego (miniface), no un render de la vista previa
rep("b.innerHTML = `${o.mi ? `<i class=\"mi\"", "b.innerHTML = `${f.jugs && o.id ? `<span class=\"mij\">${MINI(o.id)}</span>` : o.mi ? `<i class=\"mi\"")
rep("Media ${j.m}, ${j.e} años, ${j.alt} cm.`", "Media ${j.m}, ${j.e} años${j.alt ? ', ' + j.alt + ' cm' : ''}.`")
rep("G = 'Para esto el juego no tiene una animación aparte: reproduce la carrera normal (run_3_3) y le gira la columna y los brazos unos grados según el número. Acá ves esa misma carrera real, la que usa su menú Editar. Los grados de cada número ya están leídos del juego; falta confirmar a qué hueso va cada uno, y hasta entonces no los sumo.'", "G = 'El juego usa la carrera normal y le gira la columna y los brazos unos grados según el número.'")
# Salir del menu: en el juego se cierra la capa y el teclado vuelve al juego
# imagenes sueltas de Sider (miniface, escudo, emblema de liga): la misma tarjeta, con la marca data-su para que SUELTO la pinte
rep("  const MINI = id => {", "  const MINI_0 = id => {")
rep("  const ESCU = (id, n, cls = '') => {", "  const SU = (h, k, id) => SUELTO.tiene(k, id) ? h.replace('<i ', `<i data-su=\"${k}/${+id}\" `) : h, MINI = id => SU(MINI_0(id), 'player', id), ESCU = (id, n, cls = '') => SU(ESCU_0(id, n, cls), 'flag', id), LIGE = (l, pais, cls = '') => SU(LIGE_0(l, pais, cls), 'emb', l.c);\n  const ESCU_0 = (id, n, cls = '') => {")
rep("  const LIGE = (l, pais, cls = '') => {", "  const LIGE_0 = (l, pais, cls = '') => {")
# sonidos: el primero no se perdia mas (el audio tarda en arrancar): se reintenta al arrancar, y juego.js lo deja prendido al cargar
rep("} catch (e) { return; } if (AC.state !== 'running') return;", "} catch (e) { return; } if (AC.state !== 'running') { if (!son.r) { son.r = 1; AC.resume().then(() => { son.r = 0; son(k); }).catch(() => { son.r = 0; }); } return; }")
rep("  return {listo, tocar, avance,", "  return {son, listo, tocar, avance,")
rep("function sal() { if (afuera) return;", "function sal() { if (PUENTE.hay) { PUENTE.pide('cerrar'); return; } if (afuera) return;")
# --- pagina
i = h.index('<script src="escena.js">'); cab = h[:i]
cab = cab.replace('<body>', '<body class="juego">', 1).replace('</style>', open(os.path.join(A, 'juego', 'juego.css')).read() + '</style>', 1)
cab = re.sub(r'<meta name="claude:search"[^>]*>\n', '', cab)
html = cab + '<script src="juego_datos.js"></script><script src="juego.js"></script><script src="menu.js"></script>\n<script>document.getElementById("carga") && document.getElementById("carga").remove(); MENU.listo();</script>\n</body>\n</html>\n'
os.makedirs(S, exist_ok=True)
open(os.path.join(S, 'index.html'), 'w').write(html); open(os.path.join(S, 'juego_datos.js'), 'w').write(datos); open(os.path.join(S, 'menu.js'), 'w').write(m)
shutil.copy(os.path.join(A, 'juego', 'juego.js'), S)
# --- archivos de imagen y letra que usa el menu (las hojas de banderas, escudos, botines, fotos y dibujos; nada de modelos 3D)
n = 0
def copia(rel):
    global n
    o = os.path.join(P, rel); d = os.path.join(S, rel)
    if os.path.exists(o): os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy(o, d); n += os.path.getsize(o)
for f in ['pes_ui.woff2', 'pes_ui_bold.woff2', 'musculos.json', 'mov.json', 'tiros.json', 'fest.json']: copia(f)
for f in os.listdir(os.path.join(P, 'f')): copia('f/' + f)
for f in os.listdir(os.path.join(P, 'c')):
    if re.match(r'(band|esc|lig|botin|guante|fest|pict|medias|minis|mf\d+)\.webp$|(img|mf)\.json$', f): copia('c/' + f)
for f in os.listdir(os.path.join(P, 'e')):
    if re.match(r'(h\d+|c\d)\.webp$', f): copia('e/' + f)
print('pagina', len(html), 'menu.js', len(m), 'datos', len(datos), 'archivos MB', round(n / 1e6, 1))
