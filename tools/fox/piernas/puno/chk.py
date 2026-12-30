from puno import *
import trimesh
D='/home/user/w/tobillo/out_messi/'; SP_='/home/user/w/piernas3012/out/'
hs0=load('/home/user/w/piernas/fpk/pants_out_sub.fmdl')
clips=sys.argv[1:]
def lado(LP,F,N,R):
    m=trimesh.Trimesh(LP,F,process=False); cp,d,tri=trimesh.proximity.closest_point(m,R); fn=m.face_normals[tri]; vn=N[F[tri]].mean(1); fn=fn*np.sign((fn*vn).sum(1,keepdims=True)); return ((R-cp)*fn).sum(1)*1e3
for n in('short','middle','long'):
    L0=load(O+'thigh_%s.fmdl'%n); Me=load(D+'thigh_%s.fmdl'%n); v=var(n)
    for et,dr in(('antes',O),('ahora',SP_)):
        S=load(dr+'socks_%s.fmdl'%n); P=S['P']; u,inv=np.unique(np.round(P,5),axis=0,return_inverse=True);t=inv.ravel()[S['F']]
        e=np.sort(np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]),1);q,c=np.unique(e,axis=0,return_counts=True);b=np.unique(q[c==1]); b=b[u[b,1]>.2]
        vb=np.array([np.where(inv.ravel()==j)[0][0] for j in b])
        hs=sorted(set(us(S))|set(us(L0))|set(us(hs0))); ix={h:i for i,h in enumerate(hs)}
        for nm,X,LP in(('normal',L0,L0['P']),('fina',L0,L0['P']+v[1,:,:3]),('tensa',L0,L0['P']+v[4,:,:3]),('Messi',Me,Me['P'])):
            s=lado(LP,X['F'],X['N'],P[vb]); o=['reposo afuera %3.0f%% max %.1f'%((s>0).mean()*100,s.max())]
            for c_ in clips:
                M,_,_=A.clip(c_,hs); mx=[];af=[]
                for f in range(0,len(M),4):
                    a=skin(S,P,M[f],ix)[vb]; Lq=skin(X,LP,M[f],ix); Nq=skin(X,LP+X['N']*.001,M[f],ix)-Lq
                    s=lado(Lq,X['F'],Nq,a); mx.append(s.max()); af.append((s>0).mean()*100)
                o.append('%s afuera %3.0f%% max %.1f'%(c_.split('/')[-1][:12],max(af),max(mx)))
            print(n,et,nm,' | '.join(o),flush=True)
