# comprobacion del puno de las medias (30/12): puno.py = carga y distancia, chk.py CLIP = borde adentro / afuera de la piel, img.py = antes / ahora. Rutas de /home/user/w
import sys,numpy as np
R='/home/user/Pes_GraphicalUpgrade/tools/fox'
sys.path[:0]=[R+'/piernas/visor_web',R+'/piernas',R]
from fmdl import Fmdl,meshes
import animar as A
from scipy.spatial import cKDTree
V='/mnt/project-files/instalar/20261223_piernas_v11/PES21FX/textures/'; O='/home/user/w/tobillo/out/'
def var(n,suf=''):
    b=open(V+'pes_var_thigh2_%s%s.dds'%(n,suf),'rb').read(); h,w=np.frombuffer(b,'<u4',2,12); return np.frombuffer(b,'<f4',offset=148).reshape(h,w,4).astype(float)
def load(p,i=0):
    f=Fmdl(p); m=meshes(f)[i]; w=np.asarray(m['w'],float); w/=w.sum(1,keepdims=True)
    return dict(P=np.asarray(m['pos'],float),N=np.asarray(m['nrm'],float)[:,:3],w=w,i=np.asarray(m['idx']).astype(int),hb=[b['name'] for b in f.bones],F=np.asarray(m['faces']).astype(int))
def skin(X,P,M,ix):
    B=M[np.array([ix[h] if h in ix else -1 for h in X['hb']])[X['i']]]; T=(B*X['w'][:,:,None,None]).sum(1)
    return (T[:,:,:3]@P[:,:,None])[:,:,0]+T[:,:,3]
us=lambda X:[X['hb'][j] for j in np.unique(X['i'][X['w']>0])]
if __name__=='__main__':
  for n,top in (('short',.3075),('middle',.4937),('long',.6379)):
    S=load(O+'socks_%s.fmdl'%n); L=load(O+'thigh_%s.fmdl'%n); D=load(O+'thigh_%s.fmdl'%n,1); v=var(n); vd=var(n,'_dirt')
    print(n,'match piel %.4f barro %.4f'%(np.linalg.norm(v[0,:,:3]-L['P'],axis=1).max(),np.linalg.norm(vd[0,:len(D['P']),:3]-D['P'],axis=1).max()))
    k=(abs(L['P'][:,1]-top)<.03)
    for nm,r in(('A',1),('C',4),('base',7)): d=(v[r,:,:3]*L['N']).sum(1)*1000; print('  ',nm,'normal en el puno: min %.1f med %.1f max %.1f'%(d[k].min(),np.median(d[k]),d[k].max()))
    # aro del puno: vertices mas altos por angulo
    P=S['P']; up=np.zeros(len(P),bool)
    for s in(1,-1):
        q=np.where((P[:,0]*s>0)&(P[:,1]>top-.03))[0]; c=P[q].mean(0); a=np.arctan2(P[q,0]-c[0],P[q,2]-c[2]); b=((a+np.pi)/(2*np.pi)*48).astype(int)%48
        for j in range(48):
            z=q[b==j]
            if len(z): up[z[P[z,1]>P[z,1].max()-.002]]=True
    print('   aro',up.sum(),'y %.3f..%.3f'%(P[up,1].min(),P[up,1].max()))
    SH=load('/home/user/w/piernas/fpk/pants_out_sub.fmdl'); hs=sorted(set(us(SH))|set(us(S))|set(us(L)))
    print('   huesos media',us(S),'| pierna',[h for h in us(L)])
    for t in(0.,-1.,1.):
        LP=L['P']+(v[1 if t<0 else 4,:,:3] if t else 0)
        d,_=cKDTree(LP).query(P[up]); print('   reposo t',t,'aro a la piel mm: min %.1f med %.1f p90 %.1f max %.1f'%(d.min()*1e3,np.median(d)*1e3,np.percentile(d,90)*1e3,d.max()*1e3))
        for clip in sys.argv[1:]:
            M,nf,_=A.clip(clip,hs); ix={h:i for i,h in enumerate(hs)}; o=[]
            for f in range(0,len(M),2):
                a=skin(S,P,M[f],ix)[up]; b=skin(L,LP,M[f],ix); d,_=cKDTree(b).query(a); o.append((np.median(d),np.percentile(d,90),d.max()))
            o=np.array(o)*1000; print('     ',clip,'med %.1f p90 %.1f max %.1f'%tuple(o.max(0)))
