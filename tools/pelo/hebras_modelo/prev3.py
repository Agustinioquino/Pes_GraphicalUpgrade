"""Vista previa del Messi del juego: tarjetas + barba pintada (hoy) vs hebras reales + relleno + cejas + barba borrada.
Render propio en CPU con el modelo y texturas del juego y una APROXIMACION de los efectos del mod: SSS de piel en pantalla,
luz que atraviesa orejas y pelo a contraluz, brillo doble del pelo, ojo con iris y brillo de cornea. NO es el render del juego."""
import sys, os, numpy as np, numba, cv2, math
sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/crowd'); sys.path.insert(0,'/tmp/mr/scr')
import fmdl, subdividir_publico as sp
from prev2 import rast, nz, bil, rotm
from PIL import Image, ImageDraw, ImageFont
O='/tmp/mr/orig/'
EYE=[np.array([-0.0288,1.7037,0.1408]),np.array([0.0290,1.7032,0.1398])]; ER=0.0122
def sphere(c,r,n=28):
    th=np.linspace(0,np.pi,n); ph=np.linspace(0,2*np.pi,2*n,endpoint=False); T,Pp=np.meshgrid(th,ph,indexing='ij')
    d=np.stack([np.sin(T)*np.cos(Pp),np.cos(T),np.sin(T)*np.sin(Pp)],-1).reshape(-1,3); idx=np.arange(n*2*n).reshape(n,2*n); f=[]
    for i in range(n-1):
        a=idx[i];b=idx[i+1];a2=np.roll(a,-1);b2=np.roll(b,-1); f+=[np.stack([a,b,a2],1),np.stack([a2,b,b2],1)]
    return c+r*d,d,np.concatenate(f)
class Scene:
    def __init__(s,news,facetex):
        FF=fmdl.Fmdl(O+'face_high.fmdl'); HF=fmdl.Fmdl(O+'hair_high.fmdl'); fm=fmdl.meshes(FF)
        def hm(i):
            M=sp.read_mesh(HF,i); A={vf['usage']:sp.decode(vf,sp.get_attr(M,vf)) for vf in M['vfs']}
            return dict(pos=A[0],nrm=A[2],uv=A[8],uv2=A.get(9,A[8]),faces=M['faces'])
        parts=[(fm[1],0,0),(fm[2],0,0),(fm[3],0,0),(hm(1),1,1),(hm(2),0,2),(hm(3),0,2)]       # (malla, tex 0 cara / 1 pelo / 2 ojo, tipo 0 opaco / 1 alfa pelo / 2 alfa cara)
        for c in EYE:
            v,d,f=sphere(c,ER); parts.append((dict(pos=v,nrm=np.hstack([d,np.ones((len(d),1))]),uv=np.zeros((len(v),2)),faces=f),2,0))
        if not news: parts.append((hm(0),1,1))
        pel=[]                                                     # (21/12) caras de pelusa (relleno kind 4 / 5, pelusa18.py)
        newsP=[]
        for nw in news:
            D=np.load(nw); parts.append((dict(pos=D['V'],nrm=D['N'],uv=D['UV'],uv2=D['UV2'],faces=D['F']),1,1)); pel.append((len(parts)-1,(D['kind'][D['F'][:,0]]>=4) if 'kind' in D.files else None))
            newsP.append(len(parts)-1)
        V=[];N=[];U=[];U2=[];F=[];K=[];M=[];o=0
        for m,t,k in parts:
            V.append(m['pos']);N.append(m['nrm'][:,:3]);U.append(m['uv']);U2.append(m.get('uv2',m['uv']));F.append(m['faces']+o);K.append(np.full(len(m['faces']),k));M.append(np.full(len(m['faces']),t));o+=len(m['pos'])
        s.V=np.concatenate(V).astype(np.float64); s.N=nz(np.concatenate(N).astype(np.float64)); s.UV=np.concatenate(U).astype(np.float64); s.UV2=np.concatenate(U2).astype(np.float64); s.F=np.concatenate(F); s.K=np.concatenate(K).astype(np.int32); s.M=np.concatenate(M)
        s.PEL=np.zeros(len(s.F),bool); oF=np.cumsum([0]+[len(m['faces']) for m,_,_ in parts])
        for pi,fk in pel:
            if fk is not None: s.PEL[oF[pi]:oF[pi+1]]=fk
        s.KND=np.full(len(s.F),-1,np.int16)                       # (21/12) tipo de relleno por cara: 0 barba, 1 nuca, 2 cejas, 3 pestanas, 4 / 5 pelusa
        for pi,_ in pel:
            D=np.load(news[[i for i,(q,_) in enumerate(pel) if q==pi][0]])
            if 'kind' in D.files: s.KND[oF[pi]:oF[pi+1]]=D['kind'][D['F'][:,0]]
        s.hair=np.array(Image.open(os.environ.get('HAIRTEX',O+'hair_parts_bsm_alp.png'))); s.hair2=np.array(Image.open(O+'hair_parts_bsm.png')); s.face=np.array(Image.open(facetex))
        _ir=os.environ.get('IRISTEX','/mnt/project-files/instalar/20261215_ojo_messi_textura/iris_messi_1024.png')
        s.iris=np.array(Image.open(_ir).convert('RGB')) if os.path.exists(_ir) else np.full((256,256,3),(96,62,38),np.uint8)   # (19/12) sin el archivo: iris castano liso
        p0,p1,p2=s.V[s.F[:,0]],s.V[s.F[:,1]],s.V[s.F[:,2]]; a0,a1,a2=s.UV[s.F[:,0]],s.UV[s.F[:,1]],s.UV[s.F[:,2]]
        e1,e2=p1-p0,p2-p0; d1,d2=a1-a0,a2-a0; det=d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0]; det=np.where(np.abs(det)<1e-14,1e-14,det)
        s.Pv=nz((e2*d1[:,0:1]-e1*d2[:,0:1])/det[:,None])
        # (21/12) en las HEBRAS (cabeza y relleno) la direccion del pelo NO sale de la UV: tenian la UV de las tarjetas viejas, con el eje v
        # girado o dado vuelta segun la tarjeta, y grupos enteros de hebras se iluminaban como si fueran de costado (TEJAS atras y en la
        # nuca). Como en el juego (tangente del vertice), la direccion sale de la geometria: en la cinta [b, b+2, b+1] / [b+1, b+2, b+3] el
        # lado que une dos vertices con 2 de diferencia va de la raiz a la punta.
        for pi in newsP:
            fr=slice(oF[pi],oF[pi+1]); Fq=s.F[fr]; best=np.zeros((len(Fq),3))
            for i_,j_ in ((0,1),(0,2),(1,2)):
                dd=Fq[:,j_]-Fq[:,i_]; ok=np.abs(dd)==2; lo=np.where(dd>0,Fq[:,i_],Fq[:,j_]); hi=np.where(dd>0,Fq[:,j_],Fq[:,i_])
                best=np.where(ok[:,None],s.V[hi]-s.V[lo],best)
            s.Pv[fr]=np.where((np.linalg.norm(best,axis=1)>1e-9)[:,None],nz(best),s.Pv[fr])
        s.ah=np.ascontiguousarray(s.hair[...,3].astype(np.float32)/255); s.af=np.ascontiguousarray(s.face[...,3].astype(np.float32)/255)
    def proj(s,R,C,dist,fpx,W,H,ortho=False):
        q=(s.V-C)@R.T; zc=dist-q[:,2]; k=fpx/dist if ortho else fpx/zc
        return np.stack([k*q[:,0]+W/2,-k*q[:,1]+H/2,-zc],1)
def mblur(img,mask,sg):
    w=cv2.GaussianBlur(mask.astype(np.float32),(0,0),sg); return cv2.GaussianBlur(img*mask,(0,0),sg)/np.maximum(w,1e-4)
# luz del sol que cruza la piel: copia de PESSkinSunScatter (pes_skintsm.hlsli). zl = profundidad vista desde el sol (el "atlas" del mod,
# aca leido como si tuviera sus 1.17 mm por texel), lx / ly / lz = este punto en esa vista, nl = N.L, cVL = dot(V, -L).
TS_S=[0.00075299,0.00141067,0.00272213,0.0050]; TS_W=np.array([(0.113,0.007,0.007),(0.358,0.004,0.0),(0.078,0.0,0.0),(0.100,0.012,0.0)],np.float32); TS_N=[2.0,5.0,6.0,6.0]
TS_G=[0,0,1,1,1,1,1,2,2,2,2,2,2,3,3,3,3,3,3]; TS_Q=[0.7585,1.6651,0.4590,0.8446,1.1774,1.5518,2.1460,0.4172,0.7585,1.0383,1.3232,1.6651,2.2293,0.4172,0.7585,1.0383,1.3232,1.6651,2.2293]
def sun_scatter(zl,lx,ly,lz,nl,cVL,sfp,kS=1.4,z95=1.0,tex=0.00117,nrot=4,fix=False):
    kB=np.clip((0.15-nl)/0.20,0,1); kB=kB*kB*(3-2*kB); M=np.zeros(nl.shape+(3,),np.float32); st=tex*sfp; n=int(zl.shape[0]/st)
    cx=((np.arange(n)+0.5)*st).astype(np.float32); mx,my=np.meshgrid(cx,cx); Z=cv2.remap(zl,mx,my,cv2.INTER_NEAREST); Z=np.where(Z>-1e8,Z,np.nan).astype(np.float32)   # el atlas del mod: 1.17 mm por texel, profundidad del centro
    D2=None
    if fix:       # (14/12, motas rojas en el borde de la sombra) un texel del atlas sobre piel de refilon al sol cubre centimetros de profundidad pero guarda
        # una sola: la lectura acertaba o erraba de a saltos = motas. Cada lectura reparte su luz en la profundidad que cubre su texel (dz por texel,
        # diferencia del lado mas suave para no confundir un borde con una pendiente): gaussiana ensanchada con la misma energia.
        def lado(a,ax): return np.fmin(np.abs(np.roll(a,-1,ax)-a),np.abs(a-np.roll(a,1,ax)))
        with np.errstate(all='ignore'): dx=np.nan_to_num(lado(Z,1)); dy=np.nan_to_num(lado(Z,0))
        D2=((dx*dx+dy*dy)/12.0).astype(np.float32)
        cT=tex/np.sqrt(tex*tex+12.0*D2); gt=np.clip((cT-0.12)/0.33,0,1); GT=(gt*gt*(3-2*gt)).astype(np.float32)   # y la piel que el sol apenas roza (menos de ~25 grados) no cuenta como entrada: ese borde ya lo hace la dispersion en pantalla
    rot=np.random.default_rng(7).uniform(0,2*np.pi,nl.shape).astype(np.float32); lx=lx.astype(np.float32); ly=ly.astype(np.float32); lz=lz.astype(np.float32)
    if os.environ.get('GPU','0')!='0':                    # (21/12) este lazo en la placa
        import gpu_wp, prev3 as _p3; M=gpu_wp.scatter(Z,D2,GT if fix else None,kB,lx,ly,lz,rot,st,sfp,nrot,_p3)*nrot; nrot_=0
    else: nrot_=nrot
    for r in range(nrot_):
        for j in range(19):
            g=TS_G[j]; a=rot+j*2.3999632+r*2*np.pi/nrot; k=TS_Q[j]*TS_S[g]*sfp; s2=TS_S[g]**2
            ix=np.floor((lx+np.cos(a)*k)/st).astype(np.int32); iy=np.floor((ly-np.sin(a)*k)/st).astype(np.int32); ok=(ix>=0)&(ix<n)&(iy>=0)&(iy<n); ix=np.clip(ix,0,n-1); iy=np.clip(iy,0,n-1)
            zz=Z[iy,ix]; ok&=~np.isnan(zz); dz=np.maximum(np.abs(np.nan_to_num(zz)-lz)-0.0005,0)
            if D2 is None: w=np.exp(-dz*dz/(2*s2))/TS_N[g]
            else: v=s2+D2[iy,ix]; w=np.exp(-dz*dz/(2*v))*np.sqrt(s2/v)/TS_N[g]*GT[iy,ix]
            M+=np.where(ok,w,0).astype(np.float32)[...,None]*TS_W[g]
    gF=0.35*z95; hg=(1-gF*gF)/np.maximum(1+gF*gF-2*gF*np.clip(cVL,-1,1),1e-4)**1.5
    return M/nrot*(kB*hg*kS)[...,None].astype(np.float32)
def render(sc,yaw,pitch,sunAz,sunEl,W=760,H=760,dist=0.6,fpx=2600,cy=1.70,cz=0.06,ss=3,sun=3.0,amb=0.34):
    W0,H0=W,H;W*=ss;H*=ss;fpx*=ss; C=np.array([0,cy,cz]); R=rotm(yaw,pitch); F=sc.F; mmpx=dist/fpx*1000
    S=sc.proj(R,C,dist,fpx,W,H); zb,tid,bc=rast(S[F,0],S[F,1],S[F,2],sc.UV[F,0],sc.UV[F,1],sc.K,sc.ah,sc.af,W,H,0.35)
    b=np.concatenate([bc,1-bc.sum(2,keepdims=True)],2); t=np.maximum(tid,0); f=F[t]
    itp=lambda A:A[f[...,0]]*b[...,0:1]+A[f[...,1]]*b[...,1:2]+A[f[...,2]]*b[...,2:3]
    uv=itp(sc.UV).astype(np.float32); uv2=itp(sc.UV2).astype(np.float32); N=nz(itp(sc.N)); P=itp(sc.V); m=tid>=0
    ishair=(sc.K[t]==1)&m; iseye=(sc.M[t]==2)&m; isskin=m&~ishair&~iseye&(sc.M[t]<3)
    alb=np.where((sc.M[t]==1)[...,None],bil(sc.hair2,uv2[...,0],uv2[...,1])[...,:3],bil(sc.face,uv[...,0],uv[...,1])[...,:3]).astype(np.float32)/255
    if getattr(sc,'oral',None) is not None: alb=np.where((sc.M[t]==4)[...,None],bil(sc.oral,uv[...,0],uv[...,1])[...,:3].astype(np.float32)/255,alb)
    alb=alb**2.2
    az=np.deg2rad(sunAz);el=np.deg2rad(sunEl); L=np.array([np.sin(az)*np.cos(el),np.sin(el),np.cos(az)*np.cos(el)])
    up=np.array([0,1.0,0]); xx=nz(np.cross(up,L)); yy=np.cross(L,xx); RL=np.stack([xx,yy,L]); SW=3000; sfp=SW/0.36
    SL=sc.proj(RL,C,1.0,sfp,SW,SW,ortho=True); zl,_,_=rast(SL[F,0],SL[F,1],SL[F,2],sc.UV[F,0],sc.UV[F,1],sc.K,sc.ah,sc.af,SW,SW,0.35)
    q=(P-C)@RL.T; lx=sfp*q[...,0]+SW/2; ly=-sfp*q[...,1]+SW/2; lz=-(1.0-q[...,2])
    sh=np.zeros(m.shape,np.float32); offs=[(-1.5,-0.5),(0.5,-1.5),(1.5,0.5),(-0.5,1.5),(0,0),(-3,1),(3,-1),(1,3),(-1,-3)]
    for ox,oy in offs:
        zz=cv2.remap(zl,(lx+ox).astype(np.float32),(ly+oy).astype(np.float32),cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=-1e9); sh+=(zz<=lz+0.0012).astype(np.float32)
    sh/=len(offs)
    zc=cv2.remap(cv2.GaussianBlur(np.where(zl>-1e8,zl,0).astype(np.float32),(0,0),2),lx.astype(np.float32),ly.astype(np.float32),cv2.INTER_LINEAR)
    thick=np.clip(zc-lz,0,0.2)                                  # metros de material entre la luz y este punto
    eye=C+R.T@np.array([0,0,dist]); Vw=nz(eye-P); nl=(N*L).sum(-1); nv=np.clip((N*Vw).sum(-1),0,1); Hh=nz(Vw+L); nh=np.clip((N*Hh).sum(-1),0,1)
    sky=np.array([0.55,0.68,0.95],np.float32)*amb*(0.6+0.4*N[...,1:2]); sunc=np.array([1.0,0.93,0.82],np.float32)*sun
    # ---- piel: difusa -> dispersion en pantalla (rojo llega mas lejos) + luz que atraviesa lo fino (orejas, aletas de la nariz)
    E=(np.clip(nl,0,1)*sh)[...,None]*sunc; sk=isskin.astype(np.float32)[...,None]
    if getattr(sc,'occ',None) is not None: E=E*(1-sc.occk*cv2.remap(sc.occ,uv[...,0]*sc.occ.shape[1]-0.5,uv[...,1]*sc.occ.shape[0]-0.5,cv2.INTER_LINEAR))[...,None]
    Es=np.concatenate([mblur(E[...,i:i+1]*1.0,sk,sg/mmpx)[...,None] if False else mblur(E[...,i],isskin.astype(np.float32),sg/mmpx)[...,None] for i,sg in ((0,3.6),(1,1.5),(2,0.8))],-1)
    Es=0.45*E+0.55*Es
    # (14/12, Agustin: "parece como se ilumina cuando hay sombra y que no sale de donde corresponde") la cuenta de antes encendia todo el
    # lado en sombra segun el grosor del mapa, sin mirar por donde entra el sol. Ahora es la MISMA cuenta del mod en el partido
    # (pes_skintsm.hlsli, PESSkinSunScatter): 19 puntos del lado que SI recibe el sol, cada uno con su distancia real por dentro.
    trans=sun_scatter(zl,lx,ly,lz,nl,-(L*Vw).sum(-1),sfp,fix=getattr(sc,'tsfix',False))*sunc
    trans=np.stack([mblur(trans[...,i],isskin.astype(np.float32),0.8/mmpx) for i in range(3)],-1)
    a=0.38; D=a*a/(np.pi*(nh*nh*(a*a-1)+1)**2); fr=0.028+(1-0.028)*(1-np.clip((Vw*Hh).sum(-1),0,1))**5
    spS=(D*fr*np.clip(nl,0,1)*sh)[...,None]*sunc*0.35
    colS=alb*(Es+trans+sky)+spS
    if getattr(sc,'oral',None) is not None:        # interior de la boca: sombra real de labios y dientes (mapa de sombras) + oclusion de la cavidad hacia la garganta
        ism=(sc.M[t]==4)&m; cav=np.clip((P[...,2]-sc.mz[0])/(sc.mz[1]-sc.mz[0]),0,1); k=sc.mfx
        dM=E*(1-k+k*(0.40+0.60*cav))[...,None] if k>0 else (np.clip(nl,0,1))[...,None]*sunc
        aM=sky*(1-k+k*(0.12+0.88*cav**1.6))[...,None]
        a2=0.16; D2=a2*a2/(np.pi*(nh*nh*(a2*a2-1)+1)**2); sp2=(D2*fr*np.clip(nl,0,1)*(sh if k>0 else 1))[...,None]*sunc*0.5*(0.3+0.7*cav)[...,None]
        colS=np.where(ism[...,None],alb*(dM+aM)+sp2,colS)
    # ---- pelo: Marschner simplificado (R, TRT con color, TT a contraluz) + sombra en volumen
    Tn=sc.Pv[t]; tl=(Tn*L).sum(-1); tv=(Tn*Vw).sum(-1); sTL=np.sqrt(np.clip(1-tl*tl,0,1)); sTV=np.sqrt(np.clip(1-tv*tv,0,1))
    cR=np.clip(sTL*sTV-tl*tv,0,1); vol=np.exp(-thick*420)[...,None]; shh=np.maximum(sh[...,None],0.0)
    difH=(np.clip(0.2+0.8*sTL,0,1)*np.clip(nl*0.55+0.45,0,1))[...,None]*shh
    hc=np.clip(alb*2.2,0,1)
    TT=(np.clip(-(L*Vw).sum(-1),0,1)**3)[...,None]*np.exp(-thick[...,None]*300)*np.sqrt(hc)*1.6
    colH=hc*(difH*sunc*0.9+sky*0.8)+(0.045*cR[...,None]**70+0.30*hc*cR[...,None]**12)*shh*sunc+TT*sunc
    # ---- ojo: blanco con dispersion, iris de la textura del mod, brillo de cornea
    col=np.where(ishair[...,None],colH,colS)
    for c in EYE:
        d=nz(P-c); me=iseye&(np.linalg.norm(P-c,axis=-1)<ER*1.05)
        if not me.any(): continue
        g=nz(np.array([0.0,-0.03,1.0])); ct=(d*g).sum(-1); ex=d[...,0]-g[0]*ct; ey=d[...,1]-g[1]*ct; rr=np.sqrt(ex*ex+ey*ey)/0.49
        iu=0.5+ex/0.49*0.235; iv=0.5-ey/0.49*0.235; ir=bil(sc.iris,iu.astype(np.float32),iv.astype(np.float32)).astype(np.float32)/255
        ir=ir**2.2*1.6; scl=np.array([0.80,0.74,0.70],np.float32)*(1-0.25*np.clip((rr-1.2)/1.5,0,1))[...,None]
        k=np.clip((1.02-rr)/0.06,0,1)[...,None]*(ct>0)[...,None]; base=scl*(1-k)+ir*k*(1-0.35*np.clip((rr-0.9)/0.1,0,1))[...,None]
        ne=np.clip((d*L).sum(-1),0,1); he=np.clip((d*nz(Vw+L)).sum(-1),0,1)
        ce=base*((0.25+0.75*ne)[...,None]*sh[...,None]*sunc*0.8+sky*1.1)+(he**900*6+he**120*0.25)[...,None]*sh[...,None]*sunc
        col=np.where(me[...,None],ce,col)
    col=np.where(((sc.M[t]==3)&m)[...,None],np.array([0.035,0.012,0.012],np.float32)*(0.4+0.6*sh[...,None]),col)      # fondo oscuro de la boca (sin modelo de boca)
    bgv=np.linspace(0,1,H)[:,None,None]; bg=np.array([0.20,0.27,0.36],np.float32)*(1-bgv)+np.array([0.10,0.13,0.12],np.float32)*bgv
    col=np.where(m[...,None],col,bg); col=col/(1+col*0.35); col=np.clip(col,0,1)**(1/2.2)
    col=cv2.resize(col.astype(np.float32),(W0,H0),interpolation=cv2.INTER_AREA)
    return (np.clip(col,0,1)*255+0.5).astype(np.uint8)
if __name__=='__main__':
    out=sys.argv[1]; which=sys.argv[2:] or ['0','1','2','3']
    A=Scene([],O+'face_bsm_alp.png'); B=Scene(['/tmp/mr/strands_full.npz','/tmp/mr/fill.npz'],'/tmp/mr/out/tex/face_bsm_alp.png')
    views=[('A contraluz',dict(yaw=28,pitch=-4,sunAz=165,sunEl=28,dist=0.6,fpx=1750,cy=1.70,cz=0.05)),
           ('Sol de costado',dict(yaw=-18,pitch=-3,sunAz=-70,sunEl=38,dist=0.6,fpx=1750,cy=1.70,cz=0.05)),
           ('Barba y bigote',dict(yaw=22,pitch=4,sunAz=-50,sunEl=40,dist=0.6,fpx=3600,cy=1.615,cz=0.10)),
           ('Cejas y ojos',dict(yaw=10,pitch=-2,sunAz=-45,sunEl=42,dist=0.6,fpx=4200,cy=1.712,cz=0.12))]
    views=[views[int(i)] for i in which]; W=H=760; rows=[]
    for name,kw in views:
        a=render(A,W=W,H=H,**kw); b=render(B,W=W,H=H,**kw); rows.append(np.hstack([a,np.full((H,8,3),255,np.uint8),b]))
    im=Image.fromarray(np.vstack([np.vstack([r,np.full((8,r.shape[1],3),255,np.uint8)]) for r in rows])); d=ImageDraw.Draw(im); fn=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',22)
    for i,(name,kw) in enumerate(views):
        y=i*(H+8)+10; d.text((12,y),'HOY (tarjetas y barba pintada) - '+name,fill=(255,255,255),font=fn,stroke_width=2,stroke_fill=(0,0,0)); d.text((W+20,y),'NUEVO (hebras, relleno, cejas, pestañas) - '+name,fill=(255,255,255),font=fn,stroke_width=2,stroke_fill=(0,0,0))
    im.save(out); print(out,im.size)
