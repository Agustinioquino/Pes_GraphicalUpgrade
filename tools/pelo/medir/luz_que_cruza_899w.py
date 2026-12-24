# luz del sol sobre el pelo de Messi: la de hoy en el juego (PesHairLight, media de sus partes) contra pes_hair41 (899.w), con las hebras reales
import sys,os,numpy as np,ctypes
R='/home/user/Pes_GraphicalUpgrade/'; sys.path[:0]=[R+'tools/pelo/medir']; import probar_hair41 as P; D=P.compilar(); p=P.p
g=np.load('/home/user/sim/m42/g0.npz'); G=g['C'][:,1]; r=np.random.default_rng(2)
nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-9)
sys.path[:0]=[R+'tools/ojos']; import ftexio; _,t=ftexio.load('/tmp/j1/tex/sourceimages_windx11_hair_parts_bsm.ftex'); h,w=t.shape[:2]
def caso(m,nom):
    i=r.choice(np.nonzero(m)[0],150000); T=nz(g['T'][i,:3]); N=nz(g['V'][i]-np.array([0,g['V'][m][:,1].mean(),g['V'][m][:,2].mean()])); uv=g['UV2'][i]
    s=t[np.clip((uv[:,1]*h).astype(int),0,h-1),np.clip((uv[:,0]*w).astype(int),0,w-1),:3]/255.; Y=np.where(s<=.04045,s/12.92,((s+.055)/1.055)**2.4)@[.299,.587,.114]
    pig=np.rint(np.sqrt(Y)*255)/255; Yq=np.maximum(pig**2,.0015); c=np.zeros(len(i),np.int32); q=np.zeros(len(i),np.float32); sa=np.zeros((len(i),3),np.float32)
    gg=np.float32(G[i]/255); a=np.ascontiguousarray(np.repeat(Yq[:,None],3,1),np.float32); D.sig(len(i),p(a),p(gg),p(c),p(q),p(sa))
    j=np.float32(r.random(len(i))); ks=np.zeros(len(i),np.float32); nh=np.float32(np.rint(j*60)); D.bri(len(i),p(nh),p(c),p(ks)); one=np.ones(len(i),np.float32); ro=.42*one; n=np.float32(1.6*(1-q)); lum=np.maximum(pig**2,.004); alb=Yq*(.45+.55*q)*1.08
    V=nz(np.array([0.,.05,1])); vis=N@V>.1
    for sol,L in (('sol detras de la camara',[.2,.7,.7]),('sol de costado',[1,.7,0]),('contraluz',[.2,.45,-1])):
        L=nz(np.array(L)); o=np.zeros((len(i),3),np.float32); f=lambda v:np.ascontiguousarray(np.broadcast_to(v,(len(i),3)),np.float32)
        D.sol(len(i),p(np.ascontiguousarray(T,np.float32)),p(f(V)),p(f(L)),p(sa),p(j),p(ro),p(ks),p(one),p(n),p(o))
        T2=nz(T-N*np.sum(T*N,1)[:,None]*.5); sL=np.clip(T2@L,-1,1); sV=np.clip(T2@V,-1,1); od=n*1.45; dark=.6+.8*(1-pig)
        visS=np.maximum(np.exp(-n*2.47*dark),.85*np.exp(-od*(.35+1.3*j)*(1-(.22+.55*pig**2)))); Nf=nz(V-T2*sV[:,None]); Nd=nz(N*.5+Nf*.5); ww=.1+.2*pig
        dms=np.clip((Nd@L+ww)/(1+ww),0,1)*(1+(np.sqrt(np.clip(1-sL**2,0,1))-1)*.45)*(.8+.4*j)*visS
        fr=(1-abs(N@V))**3; bk=.5-.5*(V@L); relH=np.minimum(.8/np.sqrt(lum),4.5); tt=.75*fr*(.25+.75*bk)*np.exp(-od*.5)*relH; tt=tt/(1+.35*tt)
        hoy=alb*(dms+tt); nue=o@[.2126,.7152,.0722]; print('%-8s %-24s hoy (sin reflejos finos) %.4f  899.w = 1: %.4f  veces %.1f  | color R/B %.2f'%(nom,sol,hoy[vis].mean(),nue[vis].mean(),nue[vis].mean()/hoy[vis].mean(),o[vis][:,0].mean()/o[vis][:,2].mean()))
caso(G<79.5,'cabeza'); caso((G>127.5)&~g['pel'],'barba')
