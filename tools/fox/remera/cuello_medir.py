"""(31/12 vcc50i) Mide la union cuello / remera en todos los collar_*.fmdl de una carpeta nocloth de Konami: vertices compartidos con shirt_out,
diferencia de UV1 / UV2 / normal en la costura y metros por unidad de UV (tira y canesu). Uso: python3 cuello_medir.py <carpeta #Win de nocloth>"""
import sys,types,glob,os,numpy as np
src=open('os.path.join(os.path.dirname(os.path.abspath(__file__)), "fm.py")').read().replace('/home/user/repo/tools/fox','os.path.dirname(os.path.dirname(os.path.abspath(__file__)))')
fm=types.ModuleType('fm');exec(src.split("if __name__")[0],fm.__dict__)
D=sys.argv[1]
def load(p):
    f,ms=fm.meshes_all(p);return ms
def jac(p,u,F):
    # por triangulo: m por unidad de UV en u y v, angulo
    e1=p[F[:,1]]-p[F[:,0]];e2=p[F[:,2]]-p[F[:,0]];d1=u[F[:,1]]-u[F[:,0]];d2=u[F[:,2]]-u[F[:,0]]
    det=d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0];ok=abs(det)>1e-12
    Pu=(e1*d2[:,1:2]-e2*d1[:,1:2])/np.where(ok,det,1)[:,None];Pv=(e2*d1[:,0:1]-e1*d2[:,0:1])/np.where(ok,det,1)[:,None]
    return Pu,Pv,ok
sh=load(D+'/shirt_out.fmdl')
SP=np.vstack([m['attrs'][0] for m in sh]);SU2=np.vstack([m['attrs'][9] for m in sh]);SU1=np.vstack([m['attrs'][8] for m in sh]);SN=np.vstack([m['attrs'][2][:,:3] for m in sh])
print('shirt_out',len(SP))
from scipy.spatial import cKDTree
T=cKDTree(SP)
rows=[]
for p in sorted(glob.glob(D+'/collar_*.fmdl'))+sorted(glob.glob(D+'/referee_collar_*.fmdl')):
    ms=load(p);n=os.path.basename(p)[:-5]
    for mi,m in enumerate(ms):
        A=m['attrs'];P=A[0];U1=A[8];U2=A[9] if 9 in A else None;N=A[2][:,:3]
        if U2 is None: rows.append((n,mi,len(P),'sinUV2'));continue
        band=U1[:,1]>0.91
        d,i=T.query(P);seam=d<2e-4
        du2=np.linalg.norm(U2[seam]-SU2[i[seam]],axis=1) if seam.any() else np.array([np.nan])
        du1=np.linalg.norm(U1[seam]-SU1[i[seam]],axis=1) if seam.any() else np.array([np.nan])
        nn=N/np.linalg.norm(N,axis=1,keepdims=True);sn=SN/np.linalg.norm(SN,axis=1,keepdims=True)
        dn=np.degrees(np.arccos(np.clip((nn[seam]*sn[i[seam]]).sum(1),-1,1))) if seam.any() else np.array([np.nan])
        F=m['faces'];fb=band[F].all(1);fi=(~band[F]).all(1)
        Pu,Pv,ok=jac(P,U2,F)
        s=lambda f:(np.median(np.linalg.norm(Pu[f&ok],axis=1)),np.median(np.linalg.norm(Pv[f&ok],axis=1))) if (f&ok).any() else (np.nan,np.nan)
        r=np.hypot(U2[:,0]-.270,U2[:,1]-.267)
        rows.append((n,mi,len(P),int(band.sum()),int((~band).sum()),int(seam.sum()),int((seam&band).sum()),np.nanmax(du2),np.nanmax(du1),np.nanmax(dn),*s(fb),*s(fi),U1[band][:,1].min() if band.any() else np.nan,U1[band][:,1].max() if band.any() else np.nan,U1[band][:,0].min() if band.any() else np.nan,U1[band][:,0].max() if band.any() else np.nan,r[band].max() if band.any() else np.nan,r[~band].max() if (~band).any() else np.nan, U1[~band][:,1].max() if (~band).any() else np.nan))
import pickle;pickle.dump(rows,open('rows.pkl','wb'))
for r in rows[:60]: print(' '.join(f'{x:.3f}' if isinstance(x,float) else str(x) for x in r))
