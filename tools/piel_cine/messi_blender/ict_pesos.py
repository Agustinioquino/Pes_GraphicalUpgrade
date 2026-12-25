# OJO (25/12): estos pesos ya no se usan. Salian de medidas tomadas a mano como si la foto fuera de frente; los de hoy salen de medir_foto.py (ver sonrisa_ict.py)
# busca los pesos de los gestos del ICT que dan las medidas de la sonrisa de su foto (camiseta rosa)
import numpy as np, json
from scipy.optimize import lsq_linear
import sys
Z = np.load(sys.argv[1] if len(sys.argv) > 1 else '/tmp/bl/datos/ict_messi.npz'); P, E, g = Z['P'].astype(float), Z['E'].astype(float), [str(x) for x in Z['gestos']]
ani, a0, sup, borde, filo = Z['anillos'], int(Z['anillo0']), Z['sup'], Z['borde'], Z['filo']
cd = int(np.flatnonzero(sup & ~np.roll(sup, 1))[0]); ci = int(np.flatnonzero(~sup & np.roll(sup, 1))[0])
v = lambda r, c: int(ani[int(round(r)) + a0, c])
cm_s = (cd + ((ci - cd) % 74) // 2) % 74; cm_i = (ci + ((cd - ci) % 74) // 2) % 74
pts = dict(com_d=v(borde[cd], cd), com_i=v(borde[ci], ci), filo_s=v(filo[cm_s], cm_s), filo_i=v(filo[cm_i], cm_i), borde_s=v(borde[cm_s], cm_s), borde_i=v(borde[cm_i], cm_i))
print({k: np.round(P[i], 4).tolist() for k, i in pts.items()})
d23 = Z['d23_V']; tip = int(d23[:, 1].argmax()); mv = [str(x) for x in Z['mueve']]
print('punta del incisivo de abajo', np.round(d23[tip], 4), 'jawOpen la mueve', np.round(Z['d23_E'][mv.index('jawOpen')][tip], 4), '| borde incisivo de arriba y', Z['d07_V'][:, 1].min())
usar = ['mouthSmile_L', 'mouthSmile_R', 'mouthUpperUp_L', 'mouthUpperUp_R', 'mouthLowerDown_L', 'mouthLowerDown_R', 'jawOpen', 'mouthStretch_L', 'mouthStretch_R', 'mouthDimple_L', 'mouthDimple_R', 'mouthShrugUpper', 'mouthShrugLower', 'mouthFunnel', 'mouthRollLower', 'mouthRollUpper', 'mouthPress_L', 'mouthPress_R', 'mouthFrown_L', 'mouthFrown_R']
ix = [g.index(u) for u in usar]
ojos = 1.7035; cy = ojos - 0.0633
DY = -0.0007                                             # los dientes del ICT quedan un poco altos contra la foto: se bajan (sonrisa_ict.DIENTES_Y)
# objetivos: (punto, eje, valor, peso)
obj = [('com_d', 0, 0.0019 - 0.0304, 1), ('com_i', 0, 0.0019 + 0.0304, 1), ('com_d', 1, cy + 0.0005, 1), ('com_i', 1, cy - 0.0005, 1), ('filo_s', 1, cy - 0.0005, 1.5), ('filo_i', 1, cy - 0.0179, 1.5), ('borde_s', 1, cy - 0.0005 + 0.0042, 1.0), ('borde_i', 1, cy - 0.0179 - 0.0055, 0.7)]
A, b = [], []
for p, e, val, w in obj:
    A.append(w * E[ix][:, pts[p], e]); b.append(w * (val - P[pts[p], e]))
# diente de abajo: su punta a 13.3 mm bajo la linea de comisuras (solo jawOpen lo mueve)
r = np.zeros(len(usar)); r[usar.index('jawOpen')] = Z['d23_E'][mv.index('jawOpen')][tip][1]; A.append(2 * r); b.append(2 * ((cy - 0.0133) - d23[tip, 1] - DY))
previo = dict(mouthSmile_L=0.85, mouthSmile_R=0.8, mouthUpperUp_L=0.3, mouthUpperUp_R=0.3, mouthLowerDown_L=0.5, mouthLowerDown_R=0.5, jawOpen=0.15, mouthDimple_L=0.15, mouthDimple_R=0.15, mouthStretch_L=0.1, mouthStretch_R=0.1)
lam = 0.0012                                             # cuanto pesa quedarse cerca de una sonrisa normal (en metros por unidad de peso)
for i, u in enumerate(usar):
    f = np.zeros(len(usar)); f[i] = lam * (1.0 if u in previo else 2.5); A.append(f); b.append(f[i] * previo.get(u, 0.0))
A, b = np.array(A), np.array(b)
s = lsq_linear(A, b, bounds=(0, 1.0))
w = dict(zip(usar, np.round(s.x, 3).tolist())); print(json.dumps({k: x for k, x in w.items() if x > 0.004}))
D = np.tensordot(s.x, E[ix], 1)
for p, e, val, _ in obj: print('  %s eje %d: objetivo %.4f, queda %.4f' % (p, e, val, P[pts[p], e] + D[pts[p], e]))
print('  punta incisivo de abajo: objetivo %.4f, queda %.4f' % (cy - 0.0133, DY + d23[tip, 1] + s.x[usar.index('jawOpen')] * Z['d23_E'][mv.index('jawOpen')][tip][1]))
print('  labio de arriba, grosor visible (borde - filo): %.1f mm; el de abajo %.1f mm' % (1e3 * ((P + D)[pts['borde_s'], 1] - (P + D)[pts['filo_s'], 1]), 1e3 * ((P + D)[pts['filo_i'], 1] - (P + D)[pts['borde_i'], 1])))
