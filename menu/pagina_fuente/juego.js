// MENU NUEVO, MODO JUEGO (22/12): la misma pagina del menu, sin su estadio ni su jugador 3D. Atras se ve el juego.
// Agustin: "quiero que sea este menu"; "la idea es que tome bien los datos propio del juego"; "tiene que ser variabel no todas las
// bases de datos son iguales". Aca no hay ninguna lista de jugadores guardada: todo se le pide al programa (PUENTE), que lo lee de
// la base que cargo el juego. Lo que el menu le pedia a la escena 3D de la vista previa (camara, clips, luz) queda en estos objetos
// para que el juego lo lea despues; hoy no hacen nada.
window.JUEGO = true;
const PUENTE = (() => {
  const pend = new Map(); let n = 0; const wv = window.chrome && window.chrome.webview;
  if (wv) wv.addEventListener('message', e => { const m = e.data, f = m && pend.get(m.id); if (f) { pend.delete(m.id); f(m.r); } });
  // sin el programa (abierta suelta para revisar el diseno): no hay datos
  const pide = orden => wv ? new Promise(ok => { const id = ++n; pend.set(id, ok); wv.postMessage(id + ' ' + orden); }) : Promise.resolve({error: 'sin programa'});
  return {pide, hay: !!wv};
})();
const $ = id => document.getElementById(id), cv = $('c'), gl = null;
let sucio = false, mediaPedida = null, traerMedia = () => Promise.resolve(), MUS = [];
const dibujar = () => {}, BIND = {cad: [0, 0, 0], rod: [0, 0, 0], tob: [0, 0, 0]}, hpos = () => [0, 0, 0];
const cam = {yaw: 28, pitch: 6, c: [0, 0.56, 0.03], alto: 1.22};
const est = {pielN: 0, media: '', short: true, botin: true, torso: true, clip: 'parado', vel: 1, t: 0, pausa: false, seguir: true, sel: null, selK: 0, VP: new Float32Array(16), TIPOS: JUEGO_TIPOS, ponPierna() {}};
const anim = {huesos: [], clips: new Proxy({}, {get: (o, k) => o[k] || (o[k] = {cuadros: 1, fps: 30, act: [], una: 0})})};
const SUC = {avance: null};
const ESC = {listo: false, S: {hora: 15, clima: 0, pasa: 0, climaSolo: 0, viento: .12, dof: .6}, JU: {d: 0, s: 1, of: null}, jug() {}, avanza() {}, img() {},
  // "cargar el estadio" pasa a ser: traer del juego el arbol de paises, ligas, equipos y jugadores, y armar con eso los destacados
  init: async () => {
    const [A, mu] = await Promise.all([PUENTE.pide('arbol'), fetch('musculos.json').then(r => r.json()).catch(() => [])]);
    MUS = Array.isArray(mu) ? mu : (mu.musculos || []);
    if (!A || !A.paises) { JUG.error = (A && A.error) || 'no llegó la base del juego'; return; }
    JUG.arbol = A; const J = JUG.CB.J, liga = {}, equipo = {};
    for (const p of A.paises) for (const l of p.ligas) for (const e of l.eq) for (const [id] of (A.eq[e] || {j: []}).j) if (!(id in liga)) { liga[id] = l.k; equipo[id] = e; }
    JUG.liga = liga; JUG.equipo = equipo;
    const por = {}; for (const id in liga) (por[liga[id]] = por[liga[id]] || []).push(+id);
    for (const k in por) { if (k === 'SELEC' || k === 'OTROS') continue; const ids = por[k].sort((a, b) => A.jug[b][2] - A.jug[a][2] || A.jug[a][3] - A.jug[b][3]).slice(0, 8); // prometedores: hasta 21 anos, ordenados por la cuenta de promesa que hace el lector con esta misma base
      const pr = por[k].filter(id => A.jug[id][3] <= 21 && A.jug[id][5] > A.jug[id][2]).sort((a, b) => A.jug[b][5] - A.jug[a][5] || A.jug[a][3] - A.jug[b][3]).slice(0, 8);
      J.ligas[k] = {media: ids, promesas: pr}; ids.forEach(JUG.liviano); pr.forEach(JUG.liviano); }
  }};
const JUG = {arbol: null, liga: {}, equipo: {}, error: '', GE: {mano: 0, modo: 0}, st: {corr: .3, sinPel: 0},
  CB: {J: {ligas: {}, jug: {}, hab: [], pn: JUEGO_PN, apn: JUEGO_APN, bases: ['La base de tu juego'], minis: []}, act: null, pelo: [1, 1, 1]},
  // ficha liviana (lo que trae el arbol) para listas; la completa se pide al elegirlo
  liviano(id) { const J = JUG.CB.J, a = JUG.arbol.jug[id]; if (!a || J.jug[id]) return J.jug[id]; const e = JUG.arbol.eq[JUG.equipo[id]] || {n: ''}; return J.jug[id] = {n: a[0], pos: a[1], m: a[2], p: a[5] || a[2], e: a[3], eq: e.n, tid: JUG.equipo[id], liga: JUG.liga[id], mi: null, db: null}; },
  inicial() { const A = JUG.arbol; if (!A) return 0; if (JUG.pedido && A.jug[JUG.pedido]) return JUG.pedido; let m = 0; for (const id in A.jug) if (!m || A.jug[id][2] > A.jug[m][2]) m = +id; return m; },
  // "poner al jugador": pedirle al juego todos sus valores. El modelo, la cara y el kit los carga el juego, no la pagina.
  async pon(id, antes) {
    if (!id || !JUG.arbol) return; const r = await PUENTE.pide('jugador ' + id); if (!r || r.error) { console.error('jugador', id, r && r.error); return; }
    const j = JUG.liviano(id) || (JUG.CB.J.jug[id] = {eq: '', liga: '', mi: null}); Object.assign(j, {n: r.n, m: r.m, p: r.p, e: r.pr[45], alt: r.pr[46], peso: r.pr[47], pos: r.pr[0], db: [r]});
    if (antes) antes(); JUG.CB.act = {id, j};
  }};

// PRUEBA (?registro=1): le cuenta al programa cada tecla, clic y boton del mando que llega a la pagina, y en que pantalla quedo el menu
if (/[?&]registro=1/.test(location.search)) {
  const di = t => PUENTE.pide('registro ' + t + ' | pantalla ' + (window.MENU ? MENU.menu + ', fila ' + MENU.foco : '?')), t0 = performance.now(); let cu = 0, pads = '';
  addEventListener('keydown', e => setTimeout(() => di('tecla ' + e.code), 60), true);
  addEventListener('mousedown', e => setTimeout(() => di('clic ' + e.clientX + ',' + e.clientY), 60), true);
  addEventListener('focus', () => di('la pagina tiene el foco')); addEventListener('blur', () => di('la pagina perdio el foco'));
  addEventListener('gamepadconnected', e => di('mando conectado: ' + e.gamepad.id.slice(0, 60)));
  const lat = () => { cu++; const g = [...(navigator.getGamepads ? navigator.getGamepads() : [])].filter(Boolean).map(p => p.buttons.map(b => b.pressed ? 1 : 0).join('') + ' ' + p.axes.map(a => Math.round(a * 2)).join(',')).join(' / ');
    if (g !== pads) { if (pads !== '' || /1/.test(g.replace(/ [^/]*/g, ''))) di('mando ' + g); pads = g; } requestAnimationFrame(lat); };
  requestAnimationFrame(lat);
  setInterval(() => { di('cuadros de la pagina por segundo ' + (cu / 2).toFixed(1) + ' | foco ' + document.hasFocus()); cu = 0; }, 2000);
}
// (?tapa=N) cuanto del ancho tapa el fondo oscuro del menu; con 0 se ve el juego detras de todo (para las pruebas)
{ const t = /[?&]tapa=(\d+)/.exec(location.search); if (t) document.documentElement.style.setProperty('--tapa', t[1] + '%'); }
// (?jugador=ID) el jugador que se estaba editando en el juego al abrir el menu: se abre directo en su Editar jugador
{ const t = /[?&]jugador=(\d+)/.exec(location.search); JUG.pedido = t ? +t[1] : 0;
  if (JUG.pedido) { const v = setInterval(() => { if (!document.body.classList.contains('listo') || !window.MENU) return; clearInterval(v); if (JUG.arbol && JUG.arbol.jug[JUG.pedido] && MENU.menu === 'paises') MENU.ponPag('inicio', 1); }, 100); } }
