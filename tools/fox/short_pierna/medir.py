# short de Konami (reglas del exe = reposo que usa la tela) contra el muslo nuevo, en clips reales
import sys,os,numpy as np
R='/home/user/Pes_GraphicalUpgrade/tools/fox'
for p in (R,R+'/piernas',R+'/piernas/visor_web','/home/user/Pes_GraphicalUpgrade/tools'): sys.path.insert(0,p)
from fmdl import Fmdl,meshes
import animar as A
from scipy.spatial import cKDTree
def load(p,i):
    f=Fmdl(p); m=meshes(f)[i]; w=np.asarray(m['w'],float); w/=w.sum(1,keepdims=True)
    hb=[b['name'] for b in f.bones]
    return np.asarray(m['pos'],float),np.asarray(m['nrm'],float)[:,:3],w,np.asarray(m['idx']).astype(int),hb,np.asarray(m['faces']).astype(int)
SH=load('/home/user/w/piernas/fpk/pants_out_sub.fmdl',0); TH=load('/home/user/w/tobillo/out/thigh_short.fmdl',0)
def skin(X,M,ix):
    P,N,w,idx,hb,_=X; B=M[np.array([ix[h] if h in ix else -1 for h in hb])[idx]]
    T=(B*w[:,:,None,None]).sum(1); n=(T[:,:,:3]@N[:,:,None])[:,:,0]
    return (T[:,:,:3]@P[:,:,None])[:,:,0]+T[:,:,3], n/np.linalg.norm(n,axis=1,keepdims=True)
us=lambda X:[X[4][j] for j in np.unique(X[3][X[2]>0])]
hs=sorted(set(us(SH))|set(us(TH)))
def cuadros(clip):
    M,n,_=A.clip(clip,hs); ix={h:i for i,h in enumerate(hs)}
    si=A.SHORT_IDX(hs); MM=M.copy()
    if A.clip.MS is not None if hasattr(A.clip,'MS') else False: pass
    MS=A.clip.MS
    for f in range(len(M)):
        S=M[f].copy()
        if MS is not None: S[si]=MS[f]
        yield f,skin(SH,S,ix),skin(TH,M[f],ix)
if __name__=='__main__':
    print('huesos',hs)
    for c in sys.argv[1:]:
        tot=[];mal=[];far=[];mx=[]
        for f,(P,_),(T,TN) in cuadros(c):
            k=(SH[0][:,1]<0.96)
            sd=np.full(len(P),9.); dv=np.full(len(P),9.)
            for s in (1,-1):
                a=np.where(k&(SH[0][:,0]*s>0.01))[0]; b=np.where((TH[0][:,0]*s>0)&(TH[0][:,1]>0.45))[0]
                tr=cKDTree(T[b]); d,i=tr.query(P[a],k=8)
                nn=TN[b[i]].mean(1); nn/=np.linalg.norm(nn,axis=1,keepdims=True)
                sd[a]=((P[a]-T[b[i[:,0]]])*nn).sum(1); dv[a]=d[:,0]
            q=k&(sd<8); tot.append(q.sum()); mal.append((sd[q]<0).mean()*100); mx.append(-sd[q].min()*1000)
            m=q&(sd<0); far.append(((dv>0.025)&m).sum()/max(m.sum(),1)*100)
        mal=np.array(mal);mx=np.array(mx);far=np.array(far)
        print('%-45s cuadros %3d  dentro %% med %4.1f max %4.1f | hondo mm med %4.0f max %4.0f | de los de adentro, a mas de 25 mm de la piel: %4.1f %% max %.0f'%(os.path.basename(c),len(mal),np.median(mal),mal.max(),np.median(mx),mx.max(),far.mean(),far.max()))
