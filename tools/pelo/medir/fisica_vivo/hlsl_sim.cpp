// compila pes_hairsim.hlsli (el archivo del juego) en C++ y lo corre en el procesador: g++ -O2 -march=native -fopenmp -shared -fPIC hlsl_sim.cpp -o hlsl_sim.so
#include <cmath>
#include <vector>
#include <algorithm>
#include <cstdint>
#include <cstdlib>
typedef unsigned int uint;
struct float2{float x,y;};
struct float3{ float x,y,z; float3():x(0),y(0),z(0){} float3(float a,float b,float c):x(a),y(b),z(c){} };
struct float4{ float3 xyz; float w; };
static inline float3 operator+(float3 a,float3 b){return{a.x+b.x,a.y+b.y,a.z+b.z};} static inline float3 operator-(float3 a,float3 b){return{a.x-b.x,a.y-b.y,a.z-b.z};} static inline float3 operator*(float3 a,float k){return{a.x*k,a.y*k,a.z*k};}
static inline float dot(float3 a,float3 b){return a.x*b.x+a.y*b.y+a.z*b.z;} static inline float3 cross(float3 a,float3 b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};} static inline float length(float3 a){return sqrtf(dot(a,a));} static inline float3 normalize(float3 a){return a*(1/length(a));}
static inline float sat_(float x){return std::min(std::max(x,0.f),1.f);} 
namespace H{
#define FF(n) static inline float n(double x){return (float)std::n((float)x);}
FF(sin) FF(cos) FF(sqrt)
static inline float pow(double a,double b){return std::pow((float)a,(float)b);} static inline float saturate(double x){return sat_((float)x);} static inline float clamp(double x,double a,double b){return (float)std::min(std::max(x,a),b);}
static inline float max(double a,double b){return (float)std::max(a,b);} static inline float min(double a,double b){return (float)std::min(a,b);} static inline int min(int a,int b){return std::min(a,b);}
struct HsState; extern const float4*g_n; extern std::vector<HsState>*g_s; extern const float3*g_m;
#define HS_NODE(i) g_n[i]
#define HS_STATE(i) (*g_s)[i]
#define HS_MEAN(c,j) g_m[(c)*13+(j)]
#define HS_LOOP
#include "../../../../package/PES21FX/shaders/pes_hairsim.hlsli"
const float4*g_n; std::vector<HsState>*g_s; const float3*g_m;
}
using namespace H;
#include "../../../../src/hairsim_pose.h"
struct Sim{ std::vector<HsState> s; float act=0; hsp::Drv d; };
extern "C" void* hs_crear(int N){Sim*q=new Sim; q->s.resize(N); return q;}
extern "C" int hs_tam(){return sizeof(HsStrand)*1000+sizeof(HsState);}
// m = 3 x (9 giro por filas + 3 corrimiento); w = base, rafaga, remolino, direccion xyz
static void medias(Sim&q,const HsStrand*S,int Ns,int NC,std::vector<float3>&M){ std::vector<float> c(NC,0.f); M.assign(NC*13,float3());
  for(int i=0;i<Ns;i++){c[S[i].cid]+=1; for(uint j=0;j+1<S[i].n;j++)M[S[i].cid*13+j]=M[S[i].cid*13+j]+q.s[S[i].first+j].th;} for(int i=0;i<NC;i++)for(int j=0;j<13;j++)M[i*13+j]=M[i*13+j]*(1/std::max(c[i],1.f)); }
static void paso(Sim&q,const HsStrand*S,int Ns,int NC,const float4*nodes,const HsEnv&E,bool reset){ std::vector<float3> M; g_n=nodes; g_s=&q.s; if(reset)for(auto&x:q.s)x=HsState(); medias(q,S,Ns,NC,M); g_m=M.data();
#pragma omp parallel for schedule(static,256)
  for(int i=0;i<Ns;i++)HsStep(S[i],E,reset); }
static HsEnv aire(const float*w){ HsEnv E; E.wbase=w[0]; E.wgust=w[1]; E.wturb=w[2]; E.wdir={w[3],w[4],w[5]}; return E; }
// m = 3 x (9 giro por filas + 3 corrimiento); w = base, rafaga, remolino, direccion xyz
extern "C" void hs_paso(void*h,const HsStrand*S,int Ns,int NC,const float4*nodes,const float*m,const float*w,float t,float dt,float zk,int mem,int reset){ Sim&q=*(Sim*)h; HsEnv E=aire(w); HsHead*H3[3]={&E.h0,&E.h1,&E.h2};
  for(int k=0;k<3;k++){const float*a=m+12*k; H3[k]->r0={a[0],a[1],a[2]}; H3[k]->r1={a[3],a[4],a[5]}; H3[k]->r2={a[6],a[7],a[8]}; H3[k]->p={a[9],a[10],a[11]};}
  E.t=t; E.dt=dt; E.zk=zk; E.mem=mem; if(mem)q.act+=(HsActivity(E)-q.act)*std::min(dt/0.5f,1.f); E.calm=sat_((0.3f-q.act)/0.15f); paso(q,S,Ns,NC,nodes,E,reset!=0); }
// como en el juego: una pose de la cabeza por cuadro (hairsim_pose.h); reset = arranque con esa cantidad de pasos
extern "C" int hs_cuadro(void*h,const HsStrand*S,int Ns,int NC,const float4*nodes,const float*m,const float*w,float dt,int reset){ Sim&q=*(Sim*)h; hsp::Pose P; hsp::QFromM(m,P.q); for(int k=0;k<3;k++)P.c[k]=m[9+k]+hsp::kPiv[k];
  HsEnv E=aire(w); auto f=[&](const HsEnv&e,bool r){paso(q,S,Ns,NC,nodes,e,r);}; q.d.wind=(w[0]+0.3f*w[1])/10; if(const char*z=getenv("HZ"))q.d.hz=atof(z); if(reset){q.d.t=0; q.d.Start(P,E,reset,f); return reset;} int j=q.d.Jump(P); int n=q.d.Frame(P,dt,E,f); return j?-n:n; }
extern "C" void hs_puntas(void*h,const HsStrand*S,int Ns,const float4*nodes,float3*out){ Sim&q=*(Sim*)h;
  for(int i=0;i<Ns;i++){ float3 c,X=nodes[S[i].first].xyz; for(uint j=0;j+1<S[i].n;j++){float3 d=nodes[S[i].first+j+1].xyz-nodes[S[i].first+j].xyz; HsState&s=q.s[S[i].first+j]; c=c+s.th; X=X+HsRod(c,d)*(1+s.ex);} out[i]=X; } }
