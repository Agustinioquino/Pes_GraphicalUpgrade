// (22/12 q6o44g) FISICA DEL PELO EN VIVO: las cuentas de fisica35.py paso a paso, con float32 y hebra por hebra, como las va a hacer la placa.
// Se compara contra los cuadros de fisica35.py. Compilar: g++ -O3 -march=native -ffast-math -fopenmp -shared -fPIC nucleo.cpp -o nucleo.so
#include <cmath>
#include <vector>
#include <algorithm>
#include <cstring>
typedef float F;
struct V{F x,y,z;}; static inline V v(F a,F b,F c){return{a,b,c};}
static inline V operator+(V a,V b){return{a.x+b.x,a.y+b.y,a.z+b.z};} static inline V operator-(V a,V b){return{a.x-b.x,a.y-b.y,a.z-b.z};} static inline V operator*(V a,F k){return{a.x*k,a.y*k,a.z*k};}
static inline F dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;} static inline V cross(V a,V b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};} static inline F len(V a){return std::sqrt(dot(a,a));}
static inline F cl(F x,F a,F b){return std::min(std::max(x,a),b);}
static inline V rod(V p,V e){F a=len(p); if(a<1e-9f)return e; V k=p*(1/a); F c=std::cos(a),s=std::sin(a); return e*c+cross(k,e)*s+k*(dot(k,e)*(1-c));}
struct Mat{F r[9],p[3];};                                       // cabeza -> mundo
static const V PIV={0,1.62f,0};
static inline V rot(const Mat&m,V a){return{m.r[0]*a.x+m.r[1]*a.y+m.r[2]*a.z,m.r[3]*a.x+m.r[4]*a.y+m.r[5]*a.z,m.r[6]*a.x+m.r[7]*a.y+m.r[8]*a.z};}
static inline V rotT(const Mat&m,V a){return{m.r[0]*a.x+m.r[3]*a.y+m.r[6]*a.z,m.r[1]*a.x+m.r[4]*a.y+m.r[7]*a.z,m.r[2]*a.x+m.r[5]*a.y+m.r[8]*a.z};}
static inline V toW(const Mat&m,V a){V q=rot(m,a-PIV)+PIV; return{q.x+m.p[0],q.y+m.p[1],q.z+m.p[2]};}
const int MM=14,JJ=13;
struct Dat{ int Ns,NC; const F*X0,*L0,*E0,*mN,*WJ,*IJ,*ZW,*KCJ,*AX,*EXPO,*s,*KWS,*WA2,*NT,*n0,*pa,*Lt,*RNDR,*TREC,*YDEG,*PHC,*PH,*FLF,*M0,*NEAR; const int*nn,*CID; const F*par; };
struct Est{ std::vector<V> TH,OM,THo,Xp; std::vector<F> EX,VX; F ACT=0; };
enum{GK,KW,KQ,TANG,KIN,APL,KPIEL,KNL,DNL,ANI,ZMIN,PR,TRR,KREP,FRIC,VSLIP,ESTMAX};
static inline V get(const F*a,int i){return{a[3*i],a[3*i+1],a[3*i+2]};}
static V viento(F t,V Xw,V phc,V ph,F flf,F base,F gust,F tf,V d){
  const F P2=6.2831853f; F x=dot(Xw,d); F g=0.5f+0.5f*std::sin(P2*0.23f*t-x*0.8f)*std::sin(P2*0.11f*t+1.3f); g=cl(g,0,1); g*=g;
  F turb=0.25f*std::sin(P2*1.9f*tf*t+phc.x)+0.15f*std::sin(P2*3.7f*tf*t+phc.y); F sp=(base+gust*g)*(1+turb); V side=cross(d,v(0,1,0)); V up=v(0,1,0);
  V r=d*sp+side*(0.35f*std::sin(P2*1.3f*tf*t+phc.z)*sp)+up*(0.25f*sp*std::sin(P2*0.9f*tf*t+phc.y));
  F fl=cl((sp-4)/8,0,1.5f)*0.16f*std::sin(P2*flf*t+(ph.z*3.1f+(phc.z-ph.z))); return r+side*(fl*sp)+up*(0.6f*fl*sp); }
static void pose(const Dat&D,int i,const V*TH,const F*EX,V*X,V*E){ V c={0,0,0}; X[0]=get(D.X0,i*MM); for(int j=0;j<JJ;j++){c=c+TH[j]; E[j]=rod(c,get(D.E0,i*JJ+j)); X[j+1]=X[j]+E[j]*(D.L0[i*JJ+j]*(1+EX[j]));} }
extern "C" void* crear(int Ns,int NC){Est*e=new Est; e->TH.assign(Ns*JJ,V{0,0,0}); e->OM=e->TH; e->THo=e->TH; e->Xp.assign(Ns*MM,V{0,0,0}); e->EX.assign(Ns*JJ,0); e->VX=e->EX; return e;}
extern "C" void puntas(void*h,const Dat*Dp,F*out){Est&S=*(Est*)h; const Dat&D=*Dp; V X[MM],E[JJ];
 for(int i=0;i<D.Ns;i++){pose(D,i,&S.TH[i*JJ],&S.EX[i*JJ],X,E); std::memcpy(out+i*MM*3,X,sizeof(X));}}
extern "C" void iniciar(void*h,const Dat*Dp){puntas(h,Dp,(F*)((Est*)h)->Xp.data());}
// un paso. m = cabeza en t-dt, t, t+dt. wn = (base, rafaga, turbf, direccion xyz). zk = freno extra (3 al asentar), mem = 1 memoria del despeinado
extern "C" void paso(void*h,const Dat*Dp,const F*mm,F t,F tw,F DT,const F*wn,const F*g0_,F zk,int mem,F act0){
  Est&S=*(Est*)h; const Dat&D=*Dp; const F*P=D.par; const Mat*m=(const Mat*)mm; V g0={g0_[0],g0_[1],g0_[2]}; F idt=1/DT,idt2=idt*idt;
  std::vector<V> cm(D.NC*JJ,V{0,0,0}); std::vector<F> cn(D.NC,0); for(int i=0;i<D.Ns;i++){int c=D.CID[i]; cn[c]+=1; for(int j=0;j<JJ;j++)cm[c*JJ+j]=cm[c*JJ+j]+S.TH[i*JJ+j];} for(int c=0;c<D.NC;c++)for(int j=0;j<JJ;j++)cm[c*JJ+j]=cm[c*JJ+j]*(1/std::max(cn[c],1.f));
  V gL=rotT(m[1],v(0,-9.81f,0)), gd=g0+(gL-g0)*P[GK]; V d={wn[3],wn[4],wn[5]};
  if(mem){ V q={0,1.80f,0.03f}; V a=(toW(m[2],q)-toW(m[1],q)*2+toW(m[0],q))*idt2; F ws=len(viento(t,toW(m[1],q),v(0,0,0),v(0,0,0),8,wn[0],wn[1],wn[2],d)); S.ACT+=(len(a)/9.81f+ws/10-S.ACT)*std::min(DT/0.5f,1.f); }
  F calm=cl((0.3f-S.ACT)/0.15f,0,1);
#pragma omp parallel for schedule(static,256)
  for(int i=0;i<D.Ns;i++){ int n=D.nn[i]; V*TH=&S.TH[i*JJ],*OM=&S.OM[i*JJ],*TO=&S.THo[i*JJ],*XP=&S.Xp[i*MM]; F*EX=&S.EX[i*JJ],*VX=&S.VX[i*JJ]; V X[MM],E[JJ],FN[MM]; pose(D,i,TH,EX,X,E);
    V phc=get(D.PHC,i),ph=get(D.PH,i);
    for(int k=0;k<MM;k++){ int q=i*MM+k; V x0=get(D.X0,q); F ms=D.mN[q]; V Vr=(X[k]-XP[k])*idt; XP[k]=X[k];
      V wm=toW(m[0],x0),wc=toW(m[1],x0),wp=toW(m[2],x0); V aL=rotT(m[1],(wp-wc*2+wm)*idt2), vL=rotT(m[1],(wp-wm)*(0.5f*idt));
      V air=(rotT(m[1],viento(tw,wc,phc,ph,D.FLF[i],wn[0],wn[1],wn[2],d))-vL-Vr)*D.EXPO[q]; V T=E[std::min(k,JJ-1)]; air=air-T*(P[TANG]*dot(air,T)); F sp=len(air);
      FN[k]=(gd-aL+air*(D.KWS[i]*(P[KW]+P[KQ]*sp)*D.s[q]))*ms; }
    int tip=n-1; V dt=X[tip]-get(D.X0,i*MM+tip); F u=dot(dt,get(D.NT,i)); F near=D.NEAR[i]; F kin=1+(P[KIN]-1)*cl(-u/0.0015f,0,1)*near; kin+=(P[APL]-1)*cl(-dot(dt,get(D.n0,i))/0.003f,0,1)*D.pa[i];
    F dn=len(dt)/std::max(P[DNL]*D.Lt[i],1e-3f); F kfac=P[KPIEL]*cl((-u-0.0015f)/0.002f,0,4)*near+P[KNL]*std::min(dn*dn,9.f); F KA=(1+P[ANI])*(1+P[ANI]);
    V A={0,0,0},B={0,0,0},B0={0,0,0}; V Mx[JJ]; F FA[JJ],mj[JJ]; F msum=0;
    for(int j=JJ-1;j>=0;j--){ A=A+cross(X[j+1],FN[j+1]); B=B+FN[j+1]; msum+=D.mN[i*MM+j+1]; B0=g0*msum; Mx[j]=A-cross(X[j],B)-get(D.M0,i*JJ+j); FA[j]=dot(B-B0,E[j]); mj[j]=std::max(msum,1e-9f); }
    for(int j=0;j<JJ;j++){ int q=i*JJ+j; V e0=get(D.E0,q); V M=Mx[j]-e0*dot(Mx[j],e0); F wa2x=D.WA2[q],wax=std::sqrt(wa2x);
      VX[j]=(VX[j]+DT*(FA[j]/mj[j]/std::max(D.L0[q],1e-4f)-wa2x*EX[j]))/(1+2*wax*DT+wa2x*DT*DT); EX[j]=cl(EX[j]+DT*VX[j],-0.02f,P[ESTMAX]);
      F W2=D.WJ[q]*D.WJ[q],kpi=W2*kfac,w2=W2*kin/(1+P[ANI])+kpi,w=std::sqrt(w2),z=std::max(D.ZW[q]/w,P[ZMIN])*zk,wa2=w2*KA; V ax=get(D.AX,q);
      V rh=OM[j]+(M*(1/D.IJ[q])-(TH[j]-cm[D.CID[i]*JJ+j])*(W2*D.KCJ[q])-TH[j]*w2+TO[j]*(w2-kpi))*DT; F ra=dot(rh,ax)-DT*(wa2-w2)*dot(TH[j]-TO[j],ax);
      F d1=1+2*z*w*DT+w2*DT*DT,d2=1+2*z*w*DT+wa2*DT*DT; OM[j]=rh*(1/d1)+ax*(ra/d2-dot(rh,ax)/d1); V th=TH[j]+OM[j]*DT; TH[j]=th-e0*dot(th,e0); OM[j]=OM[j]-e0*dot(OM[j],e0);
      if(mem){ F dev=len(TH[j]-TO[j]); F ov=cl(dev/D.YDEG[i]-1,0,1); TO[j]=TO[j]+(TH[j]-TO[j])*(ov*std::min(P[PR]*DT,1.f)); F sj=D.s[i*MM+j]; F rate=calm/(P[TRR]*(1+0.8f*sj)*D.RNDR[i])+(1-calm)/D.TREC[i]; TO[j]=TO[j]*(1-std::min(DT*rate,1.f)); } } } }
