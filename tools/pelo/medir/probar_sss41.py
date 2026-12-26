"""Borde de sombra con el perfil nuevo de pes_sss_real.hlsli (fila 805): las 32 lecturas del shader, leidas del archivo, contra la convolucion exacta de la vista previa."""
import re,os,math,numpy as np
s=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../../package/PES21FX/shaders/pes_sss_real.hlsli'),encoding='latin-1').read()
def arr(n):
    t=re.search(n+r'\[\d+\] = \{(.*?)\};',s,re.S).group(1); t=re.sub(r'//.*','',t); return [float(x) for x in re.findall(r'(?<![a-z\d])-?\d+\.?\d*',t.replace('float3',''))]
V,S,N,G,Q=map(arr,('kSkV','kSkS','kSkN','kSmG','kSmQ')); W=np.array(arr('kSkW41')).reshape(7,3); W0=np.vstack([np.array(arr('kSkW')).reshape(6,3),np.zeros(3)]); assert len(G)==len(Q)==32 and np.allclose(W.sum(0),1,atol=.02),W.sum(0)
erf=np.vectorize(math.erf)
def shader(x,W,mmpx,rots=64):
    o=np.zeros((len(x),3)); fG=[0]+[min(max((S[g]/mmpx-.25)*4,0),1) for g in range(1,7)]; wC=W[0]+sum((1-fG[g])*W[g] for g in range(1,7))
    for r in range(rots):
        a0=2*math.pi*r/rots; acc=np.outer(x>0,wC).astype(float); ws=wC.copy()
        for i in range(32):
            g=int(G[i]); 
            if fG[g]<=0: continue
            d=Q[i]*S[g]; a=a0+i*2.3999632; q=math.floor(d*math.cos(a)/mmpx+.5)*mmpx; w=W[g]*fG[g]/N[g]; acc+=np.outer((x+q)>0,w); ws=ws+w
        o+=acc/ws/rots
    return o
x=np.linspace(-14,14,57)
for nm,WW in(('perfil de hoy',W0),('perfil v41',W)):
    ex=sum(np.outer(.5*(1+erf(x/(S[g]*math.sqrt(2)))),WW[g]) for g in range(7))/WW.sum(0)
    for mm in(.1,.3,.8): e=shader(x,WW,mm); print('%-14s %.1f mm por pixel: error maximo %.3f, medio %.4f'%(nm,mm,np.abs(e-ex).max(),np.abs(e-ex).mean()))
    L=ex@[.2126,.7152,.0722]; print('   verde / rojo segun la luz que queda:',{k:round(float(np.interp(k,L,ex[:,1]/np.maximum(ex[:,0],1e-6))),2) for k in(.7,.5,.25,.08,.04)},' (video: .83 .70 .58 .42 .31)')
