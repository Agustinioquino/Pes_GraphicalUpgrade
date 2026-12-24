// Referencia para la prueba del esfuerzo por pierna: corre dinamica() del visor (index.html) sobre los clips y deja
//   <salida>/ref.json   lo que calcula el visor (240 pasos por segundo): activacion, largo, momentos, carne
//   <salida>/clips.txt  los huesos que mide la DLL (sk_thigh / sk_leg de cada lado) por cuadro, para la prueba en C++
// uso: node ref.js <index.html> <carpeta con anim.json, anim2.., musculos.json> <salida> [clips separados por coma]
const fs = require('fs'), path = require('path');
const [html, datos, sal, lista] = process.argv.slice(2);
const L = fs.readFileSync(html, 'utf8').split('\n');
const desde = (ini, fin) => { const a = L.findIndex(l => l.startsWith(ini)); if (a < 0) throw new Error('no esta: ' + ini); let b = a; while (!fin(L[b], b)) { b++; if (b >= L.length) throw new Error('sin final: ' + ini); } return L.slice(a, b + 1).join('\n'); };
const una = ini => desde(ini, () => true);
let src = [una('const sub='), una('const norm='), desde('const NM = 16', l => l.startsWith('const VECINOS')), una('const BIND ='), una('const ang ='), desde('const ZON = [', l => l.trimEnd().endsWith(']];')),
  desde('const FINO = 8', (l, b) => (L[b + 1] || '').startsWith('function leerDin'))].join('\n');
const anim = JSON.parse(fs.readFileSync(path.join(datos, 'anim.json'), 'utf8'));
for (let i = 2; i <= (anim.partes || 1); i++) Object.assign(anim.clips, JSON.parse(fs.readFileSync(path.join(datos, 'anim' + i + '.json'), 'utf8')).clips);
anim.nb = anim.huesos.length;
const mu = JSON.parse(fs.readFileSync(path.join(datos, 'musculos.json'), 'utf8'));
const est = { grasa: 0 };
const f = new Function('anim', 'est', 'mu', src + '\nmu.forEach((m, k) => { if (m[2] && MASAS[k]) MASAS[k].splice(0, 4, ...m[2]); });\nreturn { dinamica, MASAS, NM };');
const V = f(anim, est, mu);
const nombres = lista ? lista.split(',') : Object.keys(anim.clips);
const ref = {}; let txt = '';
const H = ['sk_thigh_l', 'sk_leg_l', 'sk_thigh_r', 'sk_leg_r'].map(b => anim.huesos.indexOf(b) * 12);
for (const n of nombres) {
  const c = anim.clips[n]; if (!c) { console.error('sin clip ' + n); continue; }
  const D = V.dinamica(n), o = { cic: D.cic, NF: D.NF, cuadros: c.cuadros, fps: c.fps || 30 };
  for (const s of ['l', 'r']) { const E = D[s]; o[s] = { act: E.act.map(a => Array.from(a)), lar: E.lar.map(a => Array.from(a)), ef: Array.from(E.ef), em: Array.from(E.em), ap: Array.from(E.ap), rod: Array.from(E.rod), cad: Array.from(E.cad), tob: Array.from(E.tob),
    jig: Array.from(E.jig), jgo: Array.from(E.jgo) }; }
  o.golpes = { l: D.golpes.l.length, r: D.golpes.r.length };
  ref[n] = o;
  const nf = c.M.length / (anim.nb * 12);
  txt += `clip ${n} ${nf} ${D.cic ? 1 : 0} ${c.fps || 30} ${c.cuadros}\n`;
  for (let q = 0; q < nf; q++) txt += H.map(h => c.M.slice(q * anim.nb * 12 + h, q * anim.nb * 12 + h + 12).map(v => v.toFixed(6)).join(' ')).join(' ') + '\n';
}
fs.mkdirSync(sal, { recursive: true });
fs.writeFileSync(path.join(sal, 'ref.json'), JSON.stringify(ref));
fs.writeFileSync(path.join(sal, 'clips.txt'), txt);
console.log('clips: ' + Object.keys(ref).join(', '));
