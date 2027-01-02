# Messi con la boca abierta (mandibula girada con los pesos del modelo): piel sin y con la oclusion horneada (mapa propio, fila 645).
import sys, numpy as np, cv2
sys.path.insert(0,'/tmp/mr/scr'); sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox')
import prev3, fmdl
from prev3 import Scene, render, sphere, nz
from scipy.spatial import cKDTree
from PIL import Image, ImageDraw, ImageFont
ANG=float(sys.argv[2]) if len(sys.argv)>2 else 13.0
FF=fmdl.Fmdl('/tmp/mr/orig/face_high.fmdl'); fm=fmdl.meshes(FF); bn=[b['name'] for b in FF.bones]
wj=[]; P=[]
for mi in (1,2,3):
    m=fm[mi]; w=np.zeros(len(m['pos']))
    for k in range(4):
        nm=[bn[j] for j in m['idx'][:,k]]; f=np.array([1.0 if n in ('skf_jaw','skf_doublechin','skf_lip_b_l','skf_lip_b_r','skf_lip_b_c') else (0.5 if n in ('skf_lip_s_l','skf_lip_s_r') else 0.0) for n in nm]); w+=f*m['w'][:,k]
    wj.append(w); P.append(m['pos'])
wj=np.concatenate(wj); P=np.concatenate(P).astype(np.float64); print('vertices que siguen la mandibula', (wj>0.05).sum())
sc=Scene(['/tmp/mr/strands_full.npz','/tmp/mr/fill.npz'],'/tmp/mr/out/tex/face_bsm_alp.png')
kt=cKDTree(P); d,i=kt.query(sc.V); wv=np.where(d<0.012,wj[i],0.0); wv[:len(P)]=wj
for c in prev3.EYE: wv[np.linalg.norm(sc.V-c,axis=1)<prev3.ER*1.2]=0
piv=np.array([0,1.6369,0.0795]); a=np.radians(ANG)*wv; q=sc.V-piv; ca,sa=np.cos(a),np.sin(a)
sc.V=np.stack([q[:,0],q[:,1]*ca-q[:,2]*sa,q[:,1]*sa+q[:,2]*ca],1)+piv
n=sc.N; sc.N=nz(np.stack([n[:,0],n[:,1]*ca-n[:,2]*sa,n[:,1]*sa+n[:,2]*ca],1))
# fondo oscuro de la boca (este face.fpk no trae el modelo de la boca: dientes y lengua NO se dibujan)
v,dn,f=sphere(np.zeros(3),1.0,20); v=v*np.array([0.020,0.014,0.012])+np.array([0,1.618,0.078]); o=len(sc.V)   # solo un tapon oscuro detras de la garganta
sc.V=np.concatenate([sc.V,v]); sc.N=np.concatenate([sc.N,dn]); sc.UV=np.concatenate([sc.UV,np.zeros((len(v),2))]); sc.UV2=np.concatenate([sc.UV2,np.zeros((len(v),2))])
sc.F=np.concatenate([sc.F,f+o]); sc.K=np.concatenate([sc.K,np.zeros(len(f),np.int32)]); sc.M=np.concatenate([sc.M,np.full(len(f),3)]); sc.Pv=np.concatenate([sc.Pv,np.tile([1.0,0,0],(len(f),1))])
# modelo de la boca del mod (v36) con la textura de Messi; la fila de abajo y la lengua siguen la mandibula
MF=fmdl.Fmdl('/mnt/project-files/boca/v36/gen_k.fmdl'); mm=fmdl.meshes(MF)[0]; mbn=[b['name'] for b in MF.bones]; mw=np.zeros(len(mm['pos']))
for k in range(4): mw+=np.array([1.0 if mbn[j]=='skf_jaw' else 0.0 for j in mm['idx'][:,k]])*mm['w'][:,k]
q=mm['pos'].astype(np.float64)-piv; a=np.radians(ANG)*mw; ca,sa=np.cos(a),np.sin(a); mv=np.stack([q[:,0],q[:,1]*ca-q[:,2]*sa,q[:,1]*sa+q[:,2]*ca],1)+piv
n=mm['nrm'][:,:3].astype(np.float64); mn=nz(np.stack([n[:,0],n[:,1]*ca-n[:,2]*sa,n[:,1]*sa+n[:,2]*ca],1)); o=len(sc.V); f=mm['faces']
sc.V=np.concatenate([sc.V,mv]); sc.N=np.concatenate([sc.N,mn]); sc.UV=np.concatenate([sc.UV,mm['uv']]); sc.UV2=np.concatenate([sc.UV2,mm['uv']])
sc.F=np.concatenate([sc.F,f+o]); sc.K=np.concatenate([sc.K,np.zeros(len(f),np.int32)]); sc.M=np.concatenate([sc.M,np.full(len(f),4)]); sc.Pv=np.concatenate([sc.Pv,np.tile([1.0,0,0],(len(f),1))])
sc.oral=np.array(Image.open('/tmp/mr/oral_bsm.png')); sc.mz=(0.095,0.165); print('boca: %d vertices, %d siguen la mandibula'%(len(mv),(mw>0.5).sum()))
own=np.asarray(Image.open('/tmp/mr/sss/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255; occ=np.ascontiguousarray(own[...,2]); sc.occ=occ; sc.occk=0.55
L=[('Sol alto de frente',dict(sunAz=-8,sunEl=62)),('Sol de costado',dict(sunAz=-72,sunEl=28)),('Sol bajo de frente',dict(sunAz=12,sunEl=14)),('A contraluz',dict(sunAz=165,sunEl=30))]
L=[L[int(i)] for i in sys.argv[3:]] if len(sys.argv)>3 else L
kw=dict(yaw=10,pitch=3,dist=0.6,fpx=5200,cy=1.612,cz=0.13); W=H=640; rows=[]
for name,lk in L:
    r=[]
    for k,lab in ((0.0,'sin sombras propias'),(1.0,'con las mejoras')):
        sc.mfx=k; im=Image.fromarray(render(sc,W=W,H=H,**kw,**lk)); ImageDraw.Draw(im).text((10,8),name+' - '+lab,fill=(255,255,255),font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',20),stroke_width=2,stroke_fill=(0,0,0)); r.append(np.asarray(im))
    rows.append(np.hstack([r[0],np.full((H,8,3),255,np.uint8),r[1]]))
Image.fromarray(np.vstack([np.vstack([x,np.full((8,x.shape[1],3),255,np.uint8)]) for x in rows])).save(sys.argv[1]); print(sys.argv[1])
