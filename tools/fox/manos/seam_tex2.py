# Saltos en las costuras de la mano para cualquier textura en UV (canales 0..1): uso seam_tex.py <hand.fmdl> <nombre> <tex.npy|dds> ...
import sys; sys.path.insert(0,'/home/user/repo/tools/fox'); sys.path.insert(0,'/home/user/w/scripts')
import numpy as np
from fmdl import Fmdl, meshes
from prev_textura import sample
def load(p):
    if p.endswith('.npy'): a=np.load(p).astype(float); return a/255 if a.max()>1.5 else a
    raw=open(p,'rb').read(); h=148 if raw[84:88]==b'DX10' else 128; w=int.from_bytes(raw[16:20],'little'); hh=int.from_bytes(raw[12:16],'little')
    return np.frombuffer(raw,np.uint8,w*hh*4,h).reshape(hh,w,4).astype(float)/255
m=meshes(Fmdl(sys.argv[1]))[0]; P=m['pos'].astype(float); UV=m['uv'][:,:2].astype(float); F=m['faces']
q=np.round(P,5); _,wi=np.unique(q,axis=0,return_inverse=True); wi=wi.ravel()
E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); OPP=np.concatenate([F[:,2],F[:,0],F[:,1]])
W=np.sort(wi[E],1); key=W[:,0]*10**7+W[:,1]; o=np.argsort(key,kind='stable'); ks=key[o]; u,st,cn=np.unique(ks,return_index=True,return_counts=True)
pairs=[]
for s0,c in zip(st,cn):
    if c!=2: continue
    i0,i1=o[s0],o[s0+1]; e0=E[i0]; e1=E[i1]
    if np.allclose(UV[e0[0]],UV[e1[0]]) and np.allclose(UV[e0[1]],UV[e1[1]]) or np.allclose(UV[e0[0]],UV[e1[1]]) and np.allclose(UV[e0[1]],UV[e1[0]]): continue
    if wi[e1[0]]!=wi[e0[0]]: e1=e1[::-1]
    pairs.append((e0,OPP[i0],e1,OPP[i1]))
print('aristas de costura',len(pairs))
args=sys.argv[2:]
for nm,p in zip(args[::2],args[1::2]):
    T=load(p); S=T.shape[0]; dd=[]
    for k in (1.0,2.0):
        d=[]
        for e0,o0,e1,o1 in pairs:
            for t in (0.25,0.5,0.75):
                def s(e,op):
                    pp=UV[e[0]]+(UV[e[1]]-UV[e[0]])*t; dv=UV[op]-pp; dv=dv/max(np.linalg.norm(dv)*S,1e-9)*k; uv=pp+dv
                    return sample(T,np.array([uv[0]]),np.array([uv[1]]))[0]
                d.append(np.abs(s(e0,o0)-s(e1,o1)))
        dd.append(np.array(d))
    pass
for nm,p in zip(args[::2],args[1::2]):
    T=load(p); S=T.shape[0]; ex=[]
    for e0,o0,e1,o1 in pairs:
        for t in (0.25,0.5,0.75):
            def s(e,op,k):
                pp=UV[e[0]]+(UV[e[1]]-UV[e[0]])*t; dv=UV[op]-pp; dv=dv/max(np.linalg.norm(dv)*S,1e-9)*k; uv=pp+dv
                return sample(T,np.array([uv[0]]),np.array([uv[1]]))[0]
            a=2*s(e0,o0,1.0)-s(e0,o0,2.0); b=2*s(e1,o1,1.0)-s(e1,o1,2.0); ex.append(np.abs(a-b))
    ex=np.array(ex)
    for ch in range(T.shape[2]):
        print('%-10s canal %d: SALTO en el corte (extrapolado) med %.3f p90 %.3f p99 %.3f'%(nm,ch,np.median(ex[:,ch]),np.percentile(ex[:,ch],90),np.percentile(ex[:,ch],99)))
if 0:
    for ch in range(T.shape[2]):
        print('%-10s canal %d: a 1 texel med %.3f p90 %.3f max %.3f | a 2 texeles med %.3f p90 %.3f'%(nm,ch,np.median(dd[0][:,ch]),np.percentile(dd[0][:,ch],90),dd[0][:,ch].max(),np.median(dd[1][:,ch]),np.percentile(dd[1][:,ch],90)))
