# Compara lo que calcula la DLL (prueba.cpp -> dll.csv) con el visor (ref.js -> ref.json), clip por clip.
# uso: python3 comparar.py <ref.json> <dll.csv> [clip para ver en detalle]
import sys, json, csv, collections
import numpy as np
ref = json.load(open(sys.argv[1])); det = sys.argv[3] if len(sys.argv) > 3 else None
D = collections.defaultdict(lambda: ([], []))
with open(sys.argv[2]) as f:
    r = csv.reader(f); H = next(r)
    for row in r: D[row[0]][int(row[2])].append([float(x) for x in row[1:]])
col = {h: i - 1 for i, h in enumerate(H)}
MUS = "recto vastoL vastoM sartor bicepsF semis gemM gemL soleo tibial peron aducL aducM gracil glutMed tfl".split()   # solo rotulos del informe
def corr(a, b):
    if a.std() < 1e-4 or b.std() < 1e-4: return np.nan
    return float(np.corrcoef(a, b)[0, 1])
tot = collections.defaultdict(list)
print("%-18s %5s | act: corr  rms  | ef visor dll  | reposo v d | apoyo corr | rod corr rms | cad corr rms | tob corr rms | carne mm visor dll (p95)" % ("clip", "lado"))
for n, o in ref.items():
    for sd, s in enumerate("lr"):
        d = np.array(D[n][sd]);
        if not len(d): continue
        t = d[:, col["t"]]; E = o[s]; NF = o["NF"]; tr = np.arange(NF) / 240.0
        I = lambda v: np.interp(t, tr, np.asarray(v, dtype=float), period=(NF / 240.0 if o["cic"] else None))
        A = np.stack([I(E["act"][m]) for m in range(16)], 1); B = d[:, col["a0"]:col["a0"] + 16]
        cs = [corr(A[:, m], B[:, m]) for m in range(16)]; rms = float(np.sqrt(((A - B) ** 2).mean()))
        ef = I(E["ef"]); em = I(E["em"]); rep = 1.0 - np.clip((em - 0.12) / 0.20, 0, 1)
        jv = np.linalg.norm(np.asarray(E["jig"]).reshape(NF, 16, 3), axis=2); jd = d[:, col["j0"]:col["j0"] + 16]
        mo = [(corr(I(E[k]), d[:, col[k]]), float(np.sqrt(((I(E[k]) - d[:, col[k]]) ** 2).mean()))) for k in ("rod", "cad", "tob")]
        ca = corr(I(E["ap"]), d[:, col["ap"]])
        print("%-18s %5s | %5.2f %5.3f | %5.2f %5.2f | %4.2f %4.2f | %5.2f | %5.2f %5.1f | %5.2f %5.1f | %5.2f %5.1f | %4.1f %4.1f" % (
            n, s, np.nanmean(cs), rms, ef.mean(), d[:, col["ef"]].mean(), rep.mean(), d[:, col["reposo"]].mean(), ca, mo[0][0], mo[0][1], mo[1][0], mo[1][1], mo[2][0], mo[2][1],
            1000 * np.percentile(jv, 95), 1000 * np.percentile(jd, 95)))
        tot["corr"].append(np.nanmean(cs)); tot["rms"].append(rms); tot["ef"].append(abs(ef.mean() - d[:, col["ef"]].mean())); tot["rep"].append(abs(rep.mean() - d[:, col["reposo"]].mean()))
        for m in range(16): tot["m%d" % m].append((cs[m], float(np.sqrt(((A[:, m] - B[:, m]) ** 2).mean())), float(A[:, m].mean()), float(B[:, m].mean())))
        if det == n:
            for m in range(16): print("     %-8s corr %5.2f  medio visor %.3f dll %.3f  max visor %.3f dll %.3f" % (MUS[m], cs[m], A[:, m].mean(), B[:, m].mean(), A[:, m].max(), B[:, m].max()))
print("\nTOTAL %d piernas: correlacion media de la activacion %.3f (peor %.2f), rms %.3f, |dif de esfuerzo medio| %.3f, |dif de reposo| %.3f" % (
    len(tot["corr"]), np.nanmean(tot["corr"]), np.nanmin(tot["corr"]), np.mean(tot["rms"]), np.mean(tot["ef"]), np.mean(tot["rep"])))
for m in range(16):
    a = np.array(tot["m%d" % m]); print("  %-8s corr %5.2f  rms %.3f  medio visor %.3f dll %.3f" % (MUS[m], np.nanmean(a[:, 0]), a[:, 1].mean(), a[:, 2].mean(), a[:, 3].mean()))
