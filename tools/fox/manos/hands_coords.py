# coordenadas por texel de las dos manos (y del brazo cerca de la muneca): guarda hc.npz
import sys, numpy as np
sys.path.insert(0, '/home/user/w/tex/scripts'); from coords import *
Z = np.load('bake4k.npz'); ow = Z['owner']; P = Z['P'].astype(float); G = Z['G']
n = len(ow); FI = np.full(n, -1, np.int8); FW = np.zeros(n, np.float32); SS = np.zeros(n, np.float32); TH = np.zeros(n, np.float32)
RR = np.zeros(n, np.float32); SG = np.zeros(n, np.int8); PU = np.zeros(n, np.float32); PV = np.zeros(n, np.float32); PN = np.zeros(n, np.float32)
HS = np.zeros(n, np.int8)
for o, p in ((1, '../out4/hand_l.fmdl'), (2, '../out4/hand_r.fmdl')):
    H = hand_ctx(p)
    side_x = 1 if H['wrist'][0] > 0 else -1
    sel = np.nonzero((ow == o) | ((ow == 3) & (np.sign(P[:, 0]) == side_x)))[0]
    HS[sel] = o
    fm = np.argmax(G[sel, 0:5], 1); fw = G[sel, 0:5].max(1)
    for fi, f in enumerate(FING):
        k = (fm == fi) & (ow[sel] != 3)
        s, th, r, sg = finger_coords(P[sel][k], H['segs'][f], H['palm'], lat=H['lat'])
        idx = sel[k]; FI[idx] = fi; SS[idx] = s; TH[idx] = th; RR[idx] = r; SG[idx] = sg
    FW[sel] = fw * (ow[sel] != 3)
    d = P[sel] - H['wrist']
    PU[sel] = d @ H['lat']; PV[sel] = d @ H['up']; PN[sel] = d @ H['palm']
np.savez_compressed('hc.npz', FI=FI, FW=FW, S=SS, TH=TH, R=RR, SG=SG, PU=PU, PV=PV, PN=PN, HS=HS)
print('ok')
