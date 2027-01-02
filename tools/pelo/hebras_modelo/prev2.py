"""Vista previa: pelo de Messi (7511) con tarjetas del juego vs hebras reales en el modelo. Render propio en CPU con el modelo y las texturas del juego."""
import sys, numpy as np, numba, cv2, math
sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox'); import fmdl
from PIL import Image, ImageDraw, ImageFont
O='/tmp/mr/orig/'
sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/crowd')
@numba.njit(cache=True)
def rast(X,Y,Z,U,V,kind,at0,at1,W,H,thr):
    zb=np.full((H,W),-1e9,np.float32); tid=np.full((H,W),-1,np.int32); bc=np.zeros((H,W,2),np.float32)
    for i in range(X.shape[0]):
        x0,x1,x2=X[i,0],X[i,1],X[i,2]; y0,y1,y2=Y[i,0],Y[i,1],Y[i,2]
        mnx=max(int(math.floor(min(x0,x1,x2))),0); mxx=min(int(math.ceil(max(x0,x1,x2))),W-1)
        mny=max(int(math.floor(min(y0,y1,y2))),0); mxy=min(int(math.ceil(max(y0,y1,y2))),H-1)
        if mxx<mnx or mxy<mny: continue
        det=(x0-x2)*(y1-y2)-(x1-x2)*(y0-y2)
        if abs(det)<1e-12: continue
        at=at0 if kind[i]==1 else at1; ah,aw=at.shape
        for py in range(mny,mxy+1):
            for px in range(mnx,mxx+1):
                gx=px+0.5; gy=py+0.5
                w0=((gx-x2)*(y1-y2)-(x1-x2)*(gy-y2))/det; w1=((x0-x2)*(gy-y2)-(gx-x2)*(y0-y2))/det; w2=1-w0-w1
                if w0<-1e-5 or w1<-1e-5 or w2<-1e-5: continue
                z=w0*Z[i,0]+w1*Z[i,1]+w2*Z[i,2]
                if z<=zb[py,px]: continue
                if kind[i]>0:
                    u=w0*U[i,0]+w1*U[i,1]+w2*U[i,2]; v=w0*V[i,0]+w1*V[i,1]+w2*V[i,2]
                    fx=u*aw-0.5; fy=v*ah-0.5; ix=int(math.floor(fx)); iy=int(math.floor(fy)); tx=fx-ix; ty=fy-iy
                    ix0=min(max(ix,0),aw-1); ix1=min(max(ix+1,0),aw-1); iy0=min(max(iy,0),ah-1); iy1=min(max(iy+1,0),ah-1)
                    a=(at[iy0,ix0]*(1-tx)+at[iy0,ix1]*tx)*(1-ty)+(at[iy1,ix0]*(1-tx)+at[iy1,ix1]*tx)*ty
                    if a<thr: continue
                zb[py,px]=z; tid[py,px]=i; bc[py,px,0]=w0; bc[py,px,1]=w1
    return zb,tid,bc
nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-9)
def bil(tex,u,v):
    h,w=tex.shape[:2]; return cv2.remap(tex,(u*w-0.5).astype(np.float32),(v*h-0.5).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
class Scene:
    def __init__(s,new):
        import subdividir_publico as sp
        FF=fmdl.Fmdl(O+'face_high.fmdl'); HF=fmdl.Fmdl(O+'hair_high.fmdl'); fm=fmdl.meshes(FF)
        def hm(i):
            M=sp.read_mesh(HF,i); A={vf['usage']:sp.decode(vf,sp.get_attr(M,vf)) for vf in M['vfs']}
            return dict(pos=A[0],nrm=A[2],uv=A[8],uv2=A.get(9,A[8]),faces=M['faces'])
        # (malla, textura 0 cara / 1 pelo con color por uv2, tipo 0 opaco / 1 alfa pelo / 2 alfa cara)
        parts=[(fm[1],0,0),(fm[2],0,0),(fm[3],0,0),(hm(1),1,1),(hm(2),0,2),(hm(3),0,2)]
        if new is None: parts.append((hm(0),1,1))
        else:
            D=np.load(new); parts.append((dict(pos=D['V'],nrm=D['N'],uv=D['UV'],uv2=D['UV2'],faces=D['F']),1,1))
        V=[];N=[];U=[];U2=[];F=[];K=[];M=[];o=0
        for m,t,k in parts:
            V.append(m['pos']);N.append(m['nrm'][:,:3]);U.append(m['uv']);U2.append(m.get('uv2',m['uv']));F.append(m['faces']+o);K.append(np.full(len(m['faces']),k));M.append(np.full(len(m['faces']),t));o+=len(m['pos'])
        s.V=np.concatenate(V).astype(np.float64); s.N=nz(np.concatenate(N).astype(np.float64)); s.UV=np.concatenate(U).astype(np.float64); s.UV2=np.concatenate(U2).astype(np.float64); s.F=np.concatenate(F); s.K=np.concatenate(K).astype(np.int32); s.M=np.concatenate(M)
        s.hair=np.array(Image.open(O+'hair_parts_bsm_alp.png')); s.hair2=np.array(Image.open(O+'hair_parts_bsm.png')); s.face=np.array(Image.open(O+'face_bsm_alp.png'))
        p0,p1,p2=s.V[s.F[:,0]],s.V[s.F[:,1]],s.V[s.F[:,2]]; a0,a1,a2=s.UV[s.F[:,0]],s.UV[s.F[:,1]],s.UV[s.F[:,2]]
        e1,e2=p1-p0,p2-p0; d1,d2=a1-a0,a2-a0; det=d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0]; det=np.where(np.abs(det)<1e-14,1e-14,det)
        s.Pv=nz((e2*d1[:,0:1]-e1*d2[:,0:1])/det[:,None])
        s.ah=np.ascontiguousarray(s.hair[...,3].astype(np.float32)/255); s.af=np.ascontiguousarray(s.face[...,3].astype(np.float32)/255)
    def proj(s,R,C,dist,fpx,W,H,ortho=False):
        q=(s.V-C)@R.T; zc=dist-q[:,2]; k=fpx/dist if ortho else fpx/zc
        return np.stack([k*q[:,0]+W/2,-k*q[:,1]+H/2,-zc],1)
def rotm(yaw,pitch):
    t=np.deg2rad(yaw);p=np.deg2rad(pitch)
    Ry=np.array([[np.cos(t),0,-np.sin(t)],[0,1,0],[np.sin(t),0,np.cos(t)]]); Rx=np.array([[1,0,0],[0,np.cos(p),-np.sin(p)],[0,np.sin(p),np.cos(p)]]); return Rx@Ry
def render(sc,yaw,pitch,sunAz,sunEl,W=800,H=800,dist=0.6,fpx=2600,cy=1.755,cz=0.06,ss=3):
    W0,H0=W,H;W*=ss;H*=ss;fpx*=ss; C=np.array([0,cy,cz]); R=rotm(yaw,pitch); F=sc.F
    S=sc.proj(R,C,dist,fpx,W,H); zb,tid,bc=rast(S[F,0],S[F,1],S[F,2],sc.UV[F,0],sc.UV[F,1],sc.K,sc.ah,sc.af,W,H,0.35)
    b=np.concatenate([bc,1-bc.sum(2,keepdims=True)],2); t=np.maximum(tid,0); f=F[t]
    itp=lambda A:A[f[...,0]]*b[...,0:1]+A[f[...,1]]*b[...,1:2]+A[f[...,2]]*b[...,2:3]
    uv=itp(sc.UV).astype(np.float32); uv2=itp(sc.UV2).astype(np.float32); N=nz(itp(sc.N)); P=itp(sc.V); m=tid>=0; ishair=(sc.K[t]==1)&m
    alb=np.where((sc.M[t]==1)[...,None],bil(sc.hair2,uv2[...,0],uv2[...,1])[...,:3],bil(sc.face,uv[...,0],uv[...,1])[...,:3]).astype(np.float32)/255
    az=np.deg2rad(sunAz);el=np.deg2rad(sunEl); L=np.array([np.sin(az)*np.cos(el),np.sin(el),np.cos(az)*np.cos(el)])
    # sombra del sol: mapa de profundidad desde la luz (ortografico), mismo recorte por alfa
    up=np.array([0,1.0,0]); zx=L; xx=nz(np.cross(up,zx)); yy=np.cross(zx,xx); RL=np.stack([xx,yy,zx]); SW=2600; sfp=SW/0.34
    SL=sc.proj(RL,C,1.0,sfp,SW,SW,ortho=True); zl,_,_=rast(SL[F,0],SL[F,1],SL[F,2],sc.UV[F,0],sc.UV[F,1],sc.K,sc.ah,sc.af,SW,SW,0.35)
    q=(P-C)@RL.T; lx=sfp*q[...,0]+SW/2; ly=-sfp*q[...,1]+SW/2; lz=-(1.0-q[...,2])
    sh=np.zeros(m.shape,np.float32); offs=[(-1.2,-0.4),(0.4,-1.2),(1.2,0.4),(-0.4,1.2),(0,0)]
    for ox,oy in offs:
        zz=cv2.remap(zl,(lx+ox).astype(np.float32),(ly+oy).astype(np.float32),cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=-1e9)
        sh+=(zz<=lz+0.0012).astype(np.float32)
    sh/=len(offs)
    eye=C+R.T@np.array([0,0,dist]); Vw=nz(eye-P)
    nl=(N*L).sum(-1); Tn=sc.Pv[t]
    # pelo: difusa envolvente + dos brillos a lo largo de la hebra (Kajiya-Kay / Marschner simplificado); piel: Lambert
    tl=(Tn*L).sum(-1); tv=(Tn*Vw).sum(-1); sinTL=np.sqrt(np.clip(1-tl*tl,0,1)); sinTV=np.sqrt(np.clip(1-tv*tv,0,1))
    spec=np.clip(sinTL*sinTV-tl*tv,0,1)
    difH=np.clip(0.25+0.75*sinTL,0,1)*np.clip(nl*0.6+0.4,0,1)
    colH=alb*(0.30+1.25*difH[...,None]*sh[...,None])*1.9+(0.10*spec[...,None]**60+0.22*alb*spec[...,None]**14)*sh[...,None]*np.clip(nl+0.3,0,1)[...,None]*3
    colS=alb*(0.30+0.95*np.clip(nl,0,1)[...,None]*sh[...,None])
    col=np.where(ishair[...,None],colH,colS); bg=np.array([0.36,0.40,0.45],np.float32)
    col=np.where(m[...,None],col,bg); col=np.clip(col,0,1)**(1/1.0)
    col=cv2.resize(col.astype(np.float32),(W0,H0),interpolation=cv2.INTER_AREA)
    return (np.clip(col,0,1)*255+0.5).astype(np.uint8)
if __name__=='__main__':
    new=sys.argv[1]; out=sys.argv[2]
    A=Scene(None); B=Scene(new)
    views=[('De frente, sol alto de costado',dict(yaw=20,pitch=-8,sunAz=-40,sunEl=55,dist=0.6,fpx=2300)),
           ('Primer plano del flequillo',dict(yaw=35,pitch=-12,sunAz=-30,sunEl=50,dist=0.6,fpx=6000,cy=1.79,cz=0.10)),
           ('De costado, a contraluz',dict(yaw=95,pitch=-5,sunAz=150,sunEl=35,dist=0.6,fpx=3600,cy=1.78,cz=0.04))]
    W=H=760; rows=[]
    for name,kw in views:
        a=render(A,W=W,H=H,**kw); b=render(B,W=W,H=H,**kw); rows.append(np.hstack([a,np.full((H,8,3),255,np.uint8),b]))
    img=np.vstack([np.vstack([r,np.full((8,r.shape[1],3),255,np.uint8)]) for r in rows]); im=Image.fromarray(img); d=ImageDraw.Draw(im)
    try: fn=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',22)
    except: fn=None
    for i,(name,kw) in enumerate(views):
        y=i*(H+8)+10; d.text((12,y),'TARJETAS DEL JUEGO - '+name,fill=(255,255,255),font=fn,stroke_width=2,stroke_fill=(0,0,0)); d.text((W+20,y),'HEBRAS REALES EN EL MODELO - '+name,fill=(255,255,255),font=fn,stroke_width=2,stroke_fill=(0,0,0))
    im.save(out); print(out,im.size)
