"""La luz del pelo del juego (package/PES21FX/shaders/pes_hair41.hlsli, el archivo real) contra la de la vista previa aprobada (pelo_luz_mov._luz3).
Compila el .hlsli como C++ (hlsl_mini.h) y compara en puntos al azar. Uso: . entorno; python3 probar_hair41.py"""
import os,re,sys,subprocess,tempfile,ctypes,numpy as np
A=os.path.dirname(os.path.abspath(__file__)); R=os.path.join(A,'../../..'); sys.path[:0]=[os.path.join(A,'../hebras_modelo'),A]
def compilar():
    s=open(os.path.join(R,'package/PES21FX/shaders/pes_hair41.hlsli'),encoding='utf-8').read(); s=re.sub(r'\bout (\w+) ',r'\1& ',s)
    s=re.sub(r'(\)|\w)\.xxx',r'\1',s); d=tempfile.mkdtemp()
    open(d+'/h.cpp','w').write('#include "%s/hlsl_mini.h"\n'%A+s+'''
extern "C" void sol(int n,const float*T,const float*V,const float*L,const float*sa,const float*jit,const float*ro,const float*ks,const float*vis,const float*nn,float*o){
 for(int i=0;i<n;i++){auto f=[&](const float*p){return float3(p[3*i],p[3*i+1],p[3*i+2]);}; float3 r=PesHairSol41(f(T),f(V),f(L),f(sa),jit[i],ro[i],ks[i],vis[i],nn[i]); o[3*i]=r.x;o[3*i+1]=r.y;o[3*i+2]=r.z;}}
extern "C" void cielo(int n,const float*sa,const int*c,const float*q,float*o){for(int i=0;i<n;i++){float3 r=PesHairCielo41(float3(sa[3*i],sa[3*i+1],sa[3*i+2]),c[i],q[i]);o[3*i]=r.x;o[3*i+1]=r.y;o[3*i+2]=r.z;}}
extern "C" void sig(int n,const float*a,const float*g,int*c,float*q,float*o){for(int i=0;i<n;i++){int k;float w;PesHairClase(g[i],k,w);c[i]=k;q[i]=w;float3 r=PesHairSigma41(float3(a[3*i],a[3*i+1],a[3*i+2]),k);o[3*i]=r.x;o[3*i+1]=r.y;o[3*i+2]=r.z;}}
extern "C" void bri(int n,const float*h,const int*c,float*o){for(int i=0;i<n;i++)o[i]=PesHairBrillo41(h[i],c[i]);}
''')
    subprocess.check_call(['g++','-O2','-shared','-fPIC','-o',d+'/h.so',d+'/h.cpp']); return ctypes.CDLL(d+'/h.so')
p=lambda a:a.ctypes.data_as(ctypes.c_void_p)
def main():
    import pelo_luz_mov as M; M.valores_aprobados(); D=compilar(); g=np.random.default_rng(1); N=200000
    nz=lambda a:(a/np.linalg.norm(a,axis=-1,keepdims=True)).astype(np.float32); T,V=nz(g.normal(size=(N,3))),nz(g.normal(size=(N,3)))
    forma={'cabeza':(.743,1.037,1.388,.15,.75),'barba':(.365,1.011,2.759,.05,.6),'cejas':(.599,1.064,1.551,.2,.8)}
    for nom,(a,b,c,lo,hi) in forma.items():
        sa=np.ascontiguousarray(np.float32(g.uniform(lo,hi,N)[:,None]*np.array([a,b,c]))); jit=np.float32(g.random(N)); ro=np.full(N,.42,np.float32); ks=np.float32(np.exp(.5*g.normal(size=N))); vis=np.ones(N,np.float32); n=np.float32(g.exponential(1.0,N))
        L=nz(np.array([.5,.7,-.5])); LL=np.ascontiguousarray(np.broadcast_to(L,(N,3)),np.float32); o=np.zeros((N,3),np.float32); D.sol(N,p(T),p(V),p(LL),p(sa),p(jit),p(ro),p(ks),p(vis),p(n),p(o))
        r=M.luz3(T,V,L,sa,jit,vis,n,rough=ro,kspec=ks); cl=np.einsum('ij,j->i',V,L)
        for t,m in (('sol detras de camara',cl>.3),('de costado',abs(cl)<=.3),('contraluz',cl<-.3)):
            e=o[m]-r[m]; print('%-7s %-21s vista previa %s juego %s  error medio %.4f  p99 %.4f'%(nom,t,r[m].mean(0).round(4),o[m].mean(0).round(4),abs(e).mean(),np.percentile(abs(e),99)))
if __name__=='__main__': main()
