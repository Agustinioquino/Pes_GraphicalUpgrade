# holgura de las camisetas contra la malla de juego nueva (tipo a) y contra Konami
import sys, os, numpy as np
sys.path[:0]=["/home/user/Pes_GraphicalUpgrade/tools/fox/torso/modelado","/home/user/Pes_GraphicalUpgrade/tools/fox/torso","/home/user/Pes_GraphicalUpgrade/tools/fox"]
import medir_ropa_modelos as M, torso_modelado as TM
U="med/unif/Asset/model/character/uniform/nocloth/#Win"
d=np.load("full/modelado.npz"); T=M.load("orig/pants_out_sub.fmdl",(1,2,3)); P0,N0,F=T
C=TM.cargar("orig/pants_out_sub.fmdl"); assert np.abs(C["P"]-P0).max()<1e-6
N1=TM.normales(d["P1w"],d["Fw"])[C["inv"]]
print("normales nuevas vs archivo (coseno medio):",(TM.normales(d["Pw"],d["Fw"])[C["inv"]]*N0).sum(1).mean())
def cuerpo(P,N):
    parts=[(P,N,F),M.load("med/vivo/arm.fmdl"),M.load("med/vivo/neck.fmdl")]; off=0;A=[];B=[];Cc=[]
    for p in parts: A.append(p[0]);B.append(p[1]);Cc.append(p[2]+off);off+=len(p[0])
    return np.concatenate(A),np.concatenate(B),np.concatenate(Cc)
for n in ("shirt_out","shirt_out_tight" if len(sys.argv)>1 else "shirt_out"):
    g=M.load(os.path.join(U,n+".fmdl"))
    for nm,b in (("konami",cuerpo(P0,N0)),("nuevo",cuerpo(d["P1"],N1))):
        r=M.measure(g,b)
        for z,(pts,pct,mx,hol) in sorted(r.items()): print("%s\t%s\t%s\t%d\tafuera %.1f %%\tmax %.1f mm\tholgura %.1f mm"%(n,nm,z,pts,pct,mx,hol))
    if len(sys.argv)<2: break
