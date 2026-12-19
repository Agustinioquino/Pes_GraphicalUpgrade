import sys,numpy as np; sys.path.insert(0,'/home/user/ropa')
from fm import meshes_all
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
O='/home/user/ropa/base/orig/Asset/model/character/uniform/nocloth/#Win/'
def pts(path,skip0=False):
    f,ms=meshes_all(path); ms=ms[1:] if skip0 else ms
    return np.concatenate([m['attrs'][0] for m in ms])
B=pts('/home/user/ropa/base/body/cuerpo_u_1.fmdl',True)
def section(P,x0,w=0.012):
    s=np.abs(P[:,0]-x0)<w; return P[s]
def run(shirts,out,labels):
    fig,ax=plt.subplots(1,3,figsize=(13,7))
    for a,x0 in zip(ax,[0.0,0.07,0.13]):
        b=section(B,x0); a.scatter(b[:,2],b[:,1],s=1,c='#c08060',label='cuerpo')
        for S,c,l in zip(shirts,['#2060d0','#20a040'],labels):
            s=section(S,x0); a.scatter(s[:,2],s[:,1],s=3,c=c,label=l)
        a.set_title(f'corte de costado x={x0:.2f} m'); a.set_aspect('equal'); a.set_xlabel('z (adelante +)'); a.set_ylim(0.85,1.6); a.grid(alpha=.3)
    ax[0].legend(); plt.tight_layout(); plt.savefig(out,dpi=70)
if __name__=='__main__':
    S=pts(O+'shirt_out.fmdl'); run([S],'work/perfil_konami.png',['remera Konami'])
def run2():
    import pickle
    res=pickle.load(open('work/drape.pkl','rb'))
    S=pts(O+'shirt_out.fmdl'); N=np.concatenate(res['shirt_out'])
    run([S,N],'work/perfil_cmp.png',['Konami','nueva'])
