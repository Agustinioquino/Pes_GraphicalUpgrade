# hair_high.fmdl del Messi del juego: hebras de las tarjetas + hebras cortas de relleno (barba, pelo) + cejas (grupo de huesos 1).
# build3.py strands.npz fill.npz salida_dir
# (22/12) build3.py carpeta_de_juego41 - salida_dir : mallas ya listas por grupo de huesos (g0 / g1 / g2.npz de juego41.py), con su color de vertice (C)
import sys, struct, os, zlib, numpy as np
sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/crowd'); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import fmdl, fpk_edit, subdividir_publico as sp, fed
SRC='/tmp/mr/orig/hair_high.fmdl'; FPK='/mnt/project-files/pelo/messi_7511_juego/_win_face.fpk'; OUT=sys.argv[3]; os.makedirs(OUT,exist_ok=True)
LISTO=sys.argv[2]=='-'; A,B=(None,None) if LISTO else (np.load(sys.argv[1]),np.load(sys.argv[2])); F0=fmdl.Fmdl(SRC); MAXV=65000; MI=0
def loc(Wg,g):          # pesos por hueso del modelo -> por lugar en el grupo de huesos g
    ids=F0.groups[g]; W=Wg[:,ids].copy(); s=W.sum(1); head=ids.index([i for i,b in enumerate(F0.bones) if b['name']=='sk_head'][0]); W[s<0.05]=0; W[s<0.05,head]=1; return W/W.sum(1,keepdims=True)
def sub(D,sel,W):
    vi=np.where(sel)[0]; re=-np.ones(len(sel),int); re[vi]=np.arange(len(vi)); f=D['F']; fk=sel[f[:,0]]
    pel=(D['kind'][vi]>=4) if 'kind' in D else np.zeros(len(vi),bool)        # (21/12) pelusa de la cara (pelusa18.py: kind 4 / 5)
    return dict(V=D['V'][vi],N=D['N'][vi],T=D['T'][vi],UV=D['UV'][vi],UV2=D['UV2'][vi],W=W,F=re[f[fk]],sid=D['sid'][vi],pel=pel)
def cat(a,b):
    o={k:np.concatenate([a[k],b[k]]) for k in ('V','N','T','UV','UV2','pel')}; nb=max(a['W'].shape[1],b['W'].shape[1])
    pad=lambda w:np.hstack([w,np.zeros((len(w),nb-w.shape[1]))]); o['W']=np.concatenate([pad(a['W']),pad(b['W'])]); o['F']=np.concatenate([a['F'],b['F']+len(a['V'])]); o['sid']=np.concatenate([a['sid'],b['sid']+a['sid'].max()+1]); return o
if not LISTO: kb=B['kind']; mk=(kb<2)|(kb==4); bk=(kb==2)|(kb==5)          # (21/12) pelusa: kind 4 con la cabeza (grupo 0), kind 5 (frente) con las cejas (grupo 1)
if not LISTO: main=cat(dict(V=A['V'],N=A['N'],T=A['T'],UV=A['UV'],UV2=A['UV2'],W=A['W'],F=A['F'],sid=A['sid'],pel=np.zeros(len(A['V']),bool)),sub(B,mk,loc(B['W'][mk],0)))
if not LISTO: brow=sub(B,bk,loc(B['W'][bk],1))
else: main,brow,lashm=(dict(np.load(sys.argv[1]+'/g%d.npz'%i)) for i in (0,1,2))
# (v11, 16/12: sin el mod el VS original del juego usa R como peso de balanceo / gravedad y B como fase del viento: las hebras se
# movian y apuntaban a cualquier lado. R = 0 como la v7 y el lugar a lo largo de la hebra pasa a A)
# (v9) COLOR DE VERTICE de las hebras: R = lugar a lo largo de la hebra (0 raiz, 255 punta), B = numero al azar de la hebra (1..60, siempre
# menos de 0.25 para no chocar con la regla de la barba), G = oclusion entre hebras (0..115) + 140 en las hebras de la BARBA (G > 0.5; misma regla que tools/pelo/barba_marcar_cerca.py
# del hilo padre: mas de la mitad de los vertices pesados > 0.05 a huesos skf_*; solo el grupo de huesos 0), A = 255.
# 02f1 / c75f leen G y B (barba solo de cerca, fila 653) y pes_hairtan lee R y B en los modelos con hebras (puntas claras, hebra propia).
_col={}
def color(D,g):
    if id(D) in _col: return _col[id(D)]
    if 'C' in D: return D['C']
    sidv=D['sid']; n=len(sidv); P=D['V']; C=np.zeros((n,4)); C[:,3]=255
    stv=np.flatnonzero(np.r_[True,np.diff(sidv)!=0]); env=np.r_[stv[1:],n]
    d=np.zeros(n); d[2:]=np.linalg.norm(P[2:]-P[:-2],axis=1); d[stv]=0; d[np.minimum(stv+1,n-1)]=0      # paso entre nodos (pares izquierda / derecha)
    cs=np.cumsum(d); cs-=np.repeat(cs[stv],env-stv); tot=np.repeat(cs[env-1],env-stv); C[:,3]=np.rint(255*cs/np.maximum(tot,1e-9))   # (v11) raiz a punta en A; R = 0 (el VS original del juego usa R como peso de balanceo)
    C[:,2]=np.repeat(np.random.default_rng(7511).integers(1,61,len(stv)),env-stv)
    # (21/12) PELUSA de la cara: B = 61..63 (sigue < 0.25). 02f1 / c75f la descartan (no va al G-buffer); solo la dibuja la pasada propia (802)
    pel=D.get('pel',np.zeros(n,bool)); C[:,2]=np.where(pel,np.repeat(np.random.default_rng(7512).integers(61,64,len(stv)),env-stv),C[:,2])
    if g==0:
        skf=np.array([F0.bones[i]['name'].startswith('skf_') for i in F0.groups[0]]); W=D['W']; vb=(W[:,:len(skf)][:,skf[:W.shape[1]]]>0.05).any(1)
        fr=np.add.reduceat(vb.astype(float),stv)/(env-stv); barba=np.repeat(fr>0.5,env-stv)&~pel          # la pelusa de la mejilla no es barba
        # (v9, Agustin 12:14: "le falta un ambient oclusion ... que sombree el pelo que este debajo de otro") OCLUSION ENTRE HEBRAS horneada:
        # cuanto pelo tiene cada punto por FUERA (hacia afuera de la cabeza, 5 esferas de 1.5 mm entre 2 y 13 mm): 1 = hebra que asoma,
        # 0 = hebra tapada por muchas. Va en G junto con la marca de barba: sin barba G = 0..115, barba G = 140..255 (la regla del
        # padre, G > 0.5 = barba, sigue valiendo). 02f1 / c75f oscurecen el color del pelo con ese valor (todas las luces, tambien el cielo).
        from scipy.spatial import cKDTree
        out=P-np.array([0,1.74,0.05]); out/=np.maximum(np.linalg.norm(out,axis=1,keepdims=True),1e-9); KT=cKDTree(P); tau=np.zeros(n)
        for t in (0.002,0.004,0.006,0.009,0.013): tau+=KT.query_ball_point(P+out*t,0.0015,return_length=True,workers=-1)
        t0=np.percentile(tau,60)/0.3; ao=np.exp(-tau/max(t0,1.0)); ao=np.minimum.reduceat(ao.reshape(-1),np.arange(0,n,2)).repeat(2)[:n] if n%2==0 else ao
        C[:,1]=np.where(barba,140+115*ao,115*ao)
        print('  barba: %d hebras (%d vertices) con G de 140 a 255; oclusion entre hebras p10 / 50 / 90 = %.2f / %.2f / %.2f'%((fr>0.5).sum(),int(barba.sum()),*np.percentile(ao,[10,50,90])))
    else: C[:,1]=115
    _col[id(D)]=C; return C
jobs=[]         # (datos, desde, hasta, grupo de huesos)
MAXI=65520      # (v7) el juego guarda la cantidad de indices de cada malla en 16 bits: con mas de 65535 dibuja solo el resto (se veia un 20 % del pelo)
MARCA=256       # (22/12) mallas de juego41.py por tanda t (0..4): triangulos = 1024 k + 256 + t (se completa con triangulos vacios): asi la DLL sabe que tanda
# es cada dibujo sin tablas aparte y puede saltearla de lejos (hairown.cpp HairLodTanda). Tanda 5 = siempre (cejas, pestanas): nunca 256..260.
def partir(D,g):
    tn=D.get('tn'); maxi=MAXI if tn is None else (21*1024+MARCA)*3
    nv=len(D['V']); f0=np.sort(D['F'][:,0]); c=0
    while c<nv:
        e=min(c+MAXV,nv); base=np.searchsorted(f0,c)
        if tn is not None: e=min(e,c+int(np.searchsorted(tn[c:],tn[c],side='right')))
        while True:
            if e<nv:
                while D['sid'][e]==D['sid'][e-1]: e-=1
            if (np.searchsorted(f0,e)-base)*3<=maxi: break
            e=int(f0[base+maxi//3])
        assert e>c; jobs.append((D,c,e,g)); c=e
partir(main,0); partir(brow,1)
if LISTO: partir(lashm,2)
elif (kb==3).any(): lashm=sub(B,kb==3,loc(B['W'][kb==3],2)); partir(lashm,2)
nextra=len(jobs)-1
E=fed.Fed(open(SRC,'rb').read()); b=E.b0
e1=bytes(b[3][0x30*MI:0x30*MI+0x30]); fidx=struct.unpack_from('<H',e1,8)[0]; lod=struct.unpack_from('<Q',e1,0x18)[0]
nmf,nvf,x1,x2,fmf,fvf=struct.unpack_from('<BBBBHH',b[9],8*fidx); nl=struct.unpack_from('<I',b[16],0)[0]
g2=[i for i in range(E.cnt(2)) if struct.unpack_from('<IHHHH',b[2],32*i)[2]>0 and struct.unpack_from('<IHHHH',b[2],32*i)[3]==MI][0]
ids=[MI]; first=E.cnt(3)
for j in range(nextra):
    ne=bytearray(e1); struct.pack_into('<H',ne,6,jobs[j+1][3]); struct.pack_into('<H',ne,8,E.cnt(9)); struct.pack_into('<Q',ne,0x18,E.cnt(17))
    b[9]+=struct.pack('<BBBBHH',nmf,nvf,x1,x2,E.cnt(10),E.cnt(11)); b[10]+=bytes(b[10][8*fmf:8*(fmf+nmf)]); b[11]+=bytes(b[11][4*fvf:4*(fvf+nvf)]); b[17]+=bytes(b[17][8*lod:8*(lod+nl)])
    ids.append(E.cnt(3)); b[3]+=ne
ng=bytearray(b[2][32*g2:32*g2+32]); struct.pack_into('<HH',ng,6,nextra,first); b[2]+=ng
open(OUT+'/_tmp.fmdl','wb').write(E.bytes()); F=fmdl.Fmdl(OUT+'/_tmp.fmdl'); M=sp.read_mesh(F,MI)
new={}; chk=[]
for (D,a,z,g),mi in zip(jobs,ids):
    nc=z-a; fs=D['F']; sel=(fs[:,0]>=a)&(fs[:,0]<z); Fc=fs[sel]-a; assert Fc.min()>=0 and Fc.max()<nc
    if D.get('tn') is not None:
        t_=int(D['tn'][a]); assert (D['tn'][a:z]==t_).all(); n_=len(Fc); q_=(MARCA+t_-n_)%1024 if t_<5 else (1 if 0<=n_%1024-MARCA<5 else 0)*8; Fc=np.vstack([Fc,np.zeros((q_,3),Fc.dtype)]); assert len(Fc)*3<=65535 and (len(Fc)%1024-MARCA==t_ if t_<5 else not 0<=len(Fc)%1024-MARCA<5)
    streams=[]
    for si,st in enumerate(M['streams']):
        raw=np.zeros((nc,st['stride']),np.uint8); raw[:]=st['raw'][0]; streams.append(dict(st,raw=raw,moff=10**9+mi*10+si))
    def put(usage,val):
        vf=[v for v in M['vfs'] if v['usage']==usage][0]; streams[vf['s']]['raw'][:,vf['voff']:vf['voff']+sp.SIZE[vf['fmt']]]=sp.encode(vf,val)
    W=D['W'][a:z]; o=np.argsort(-W,1)[:,:4]; w4=np.take_along_axis(W,o,1); nod=D['nod'][a:z] if 'nod' in D else np.zeros(nc,np.int32)
    w4[nod>0,2:]=0                                                         # (22/12) pelo que se mueve en vivo: hasta 2 huesos (el tercero pesaba menos de 3 %)
    w4=w4/w4.sum(1,keepdims=True); wq=np.rint(w4*255).astype(int); wq[:,0]+=255-wq.sum(1); o=np.where(wq>0,o,0); oh=o.copy(); R=color(D,g)[a:z].copy()
    # NUMERO DE NODO (pes_hairsim_vs.hlsli) en los lugares de hueso con peso 0: 24 bits con 1 hueso; con 2, 16 bits y los 4 de arriba en R (0..15)
    u1=(nod>0)&(wq[:,1]==0); u2=(nod>0)&(wq[:,1]>0); assert (nod<1<<20).all() and (R[nod>0,0]==0).all()
    for k_ in range(3): o[u1,1+k_]=nod[u1]>>(8*k_)&255
    for k_ in range(2): o[u2,2+k_]=nod[u2]>>(8*k_)&255
    R[u2,0]=nod[u2]>>16
    assert (wq>=0).all() and (wq.sum(1)==255).all() and oh.max()<len(F0.groups[g])
    put(0,D['V'][a:z]); put(2,np.hstack([D['N'][a:z],np.ones((nc,1))])); put(14,D['T'][a:z]); put(3,R); put(1,wq.astype(float)); put(7,o.astype(float)); put(8,D['UV'][a:z]); put(9,D['UV2'][a:z])
    new[mi]=(nc,Fc,streams); chk.append((mi,D,a,z,Fc,g,R,nod,wq))
SINCAP=os.environ.get('PES_SIN_CASQUETE')=='1'      # (v6) el casquete del pelo viejo (malla 1: capa pintada bajo el pelo) deja manchas en bloque en el nacimiento:
if SINCAP:                                            # se dejan sus vertices y tablas como estan y todas sus caras pasan a tener area cero (no dibuja nada)
    M1=sp.read_mesh(F,1); new[1]=(M1['nvert'],np.zeros_like(M1['faces']),[dict(st,moff=10**9+500+si) for si,st in enumerate(M1['streams'])])
out=sp.rebuild(F,new); open(OUT+'/hair_high.fmdl','wb').write(out); os.remove(OUT+'/_tmp.fmdl')
G=fmdl.Fmdl(OUT+'/hair_high.fmdl'); ok=True
for m in (1,2,3):
    x=sp.read_mesh(F0,m); y=sp.read_mesh(G,m); vac=SINCAP and m==1
    same=x['nvert']==y['nvert'] and all((p['raw']==q['raw']).all() for p,q in zip(x['streams'],y['streams'])) and ((y['faces']==0).all() and len(y['faces'])==len(x['faces']) if vac else (x['faces']==y['faces']).all()) and G.d[y['entry']:y['entry']+10]==F0.d[x['entry']:x['entry']+10]
    print('  malla %d %s: %s'%(m,'(casquete) con los mismos vertices y caras de area cero' if vac else 'original identica',same)); ok&=bool(same)
tv=tf=0
for mi,D,a,z,Fc,g,R,nod,wq in chk:
    y=sp.read_mesh(G,mi); At={vf['usage']:sp.decode(vf,sp.get_attr(y,vf)) for vf in y['vfs']}; mat,grp=struct.unpack_from('<HH',G.d,y['entry']+4)
    e=np.abs(At[0]-D['V'][a:z]).max(); eu=(np.abs(At[8]-D['UV'][a:z])*2048).max()
    ec=np.abs(At[3]-R).max(); I=At[7].astype(int); n2=I[:,2]|I[:,3]<<8|np.rint(At[3][:,0]).astype(int)<<16; n1=I[:,1]|I[:,2]<<8|I[:,3]<<16; lee=np.where(wq[:,1]>0,n2,n1); mv=(At[3][:,2]>=1)&(At[3][:,2]<=60)&(At[3][:,1]<=79)      # lo mismo que lee el VS
    good=(np.where(mv,lee,0)==nod).all() and ec<0.6 and At[3][:,2].max()<=63 and e<1e-6 and eu<1.1 and y['nvert']<=MAXV and y['faces'].size<=MAXI and (At[1].sum(1)==255).all() and mat==0 and grp==g and np.where(wq>0,I,0).max()<len(G.groups[grp]) and (y['faces']==Fc).all()
    print('  malla %d: %d vertices, %d caras, grupo de huesos %d | error %.1g m, UV %.2f tex -> %s'%(mi,y['nvert'],len(y['faces']),grp,e,eu,'bien' if good else 'MAL')); ok&=bool(good); tv+=y['nvert']; tf+=len(y['faces'])
print('  total hebras: %d vertices, %d triangulos en %d mallas'%(tv,tf,len(chk)))
ok&=G.strings==F0.strings and G.bones==F0.bones and G.groups==F0.groups
E2=fed.Fed(out); E0=fed.Fed(open(SRC,'rb').read()); ok&=all(E2.b0[t]==E0.b0[t] for t in (0,1,4,5,6,7,8,12,13,16,18,20))
# (21/12, v25) PES_SIN_TIRA=1: la tira de pestanas del juego (face_high malla 4, fox_eyelash_mat) queda con sus vertices y tablas
# pero todas sus caras de area cero: Messi lleva sus pestanas de hebras dentro de hair_high (relleno kind 3) y las pestanas de la DLL
# (fila 562, pes_lashhair_gs: plantan pelos sobre los triangulos de la tira) no se dibujan encima (con triangulos degenerados el GS sale
# sin dibujar: ib/ic quedan sin asignar). La cara (mallas 0-3 y 5) queda identica.
SINTIRA=os.environ.get('PES_SIN_TIRA')=='1'; outF=None
if SINTIRA:
    FS=O_FACE='/tmp/mr/orig/face_high.fmdl'; FF0=fmdl.Fmdl(FS); M4=sp.read_mesh(FF0,4)
    outF=sp.rebuild(FF0,{4:(M4['nvert'],np.zeros_like(M4['faces']),[dict(st,moff=10**9+700+si) for si,st in enumerate(M4['streams'])])})
    open(OUT+'/face_high.fmdl','wb').write(outF); GF=fmdl.Fmdl(OUT+'/face_high.fmdl')
    for m in range(len(fmdl.meshes(FF0))):
        x=sp.read_mesh(FF0,m); y=sp.read_mesh(GF,m)
        same=x['nvert']==y['nvert'] and all((p_['raw']==q_['raw']).all() for p_,q_ in zip(x['streams'],y['streams'])) and (((y['faces']==0).all() and len(y['faces'])==len(x['faces'])) if m==4 else (x['faces']==y['faces']).all())
        print('  face_high malla %d %s: %s'%(m,'(tira de pestanas) caras de area cero' if m==4 else 'identica',same)); ok&=bool(same)
    ok&=GF.strings==FF0.strings and GF.bones==FF0.bones and GF.groups==FF0.groups
f=fpk_edit.read(open(FPK,'rb').read())
for e_ in f['ents']:
    if e_[0].endswith('hair_high.fmdl'): fpk_edit.put(f,e_[0],out)
    if outF is not None and e_[0].endswith('face_high.fmdl'): fpk_edit.put(f,e_[0],outF)
blob=fpk_edit.write(f); open(OUT+'/face.fpk','wb').write(blob); g_=fpk_edit.read(blob); f0=fpk_edit.read(open(FPK,'rb').read())
for a_,b_ in zip(f0['ents'],g_['ents']): ok&=(a_[1]==b_[1])!=(b_[0].endswith('hair_high.fmdl') or (outF is not None and b_[0].endswith('face_high.fmdl')))
print('face.fpk %d bytes CRC %08X |'%(len(blob),zlib.crc32(blob)),'TODO OK' if ok else 'REVISAR')
