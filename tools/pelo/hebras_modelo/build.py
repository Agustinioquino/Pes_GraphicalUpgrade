# Arma el hair_high.fmdl de Messi con hebras reales: la malla 1 (tarjetas) se reemplaza por hebras y se agregan mallas con el mismo material para el resto.
import sys, struct, hashlib, os, numpy as np
sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/crowd')
import fmdl, fpk_edit, subdividir_publico as sp
sys.path.insert(0,"/tmp/mh/scr"); import fed
SRC='/tmp/mh/orig/hair_high.fmdl'; OUT=sys.argv[2]; os.makedirs(OUT,exist_ok=True)
C=np.load(sys.argv[1]); sid=C['sid']; nv=len(C['V']); MAXV=65000
# cortes por hebra entera
cuts=[0]
while cuts[-1]<nv:
    e=min(cuts[-1]+MAXV,nv)
    if e<nv:
        while sid[e]==sid[e-1]: e-=1
    cuts.append(e)
nm=len(cuts)-1; nextra=nm-1
E=fed.Fed(open(SRC,"rb").read()); b=E.b0
e1=bytes(b[3][0x30:0x60]); fidx=struct.unpack_from('<H',e1,8)[0]; lod=struct.unpack_from('<Q',e1,0x18)[0]
nmf,nvf,x1,x2,fmf,fvf=struct.unpack_from('<BBBBHH',b[9],8*fidx); nl=struct.unpack_from('<I',b[16],0)[0]
_,g,c,f,bb=struct.unpack_from('<IHHHH',b[2],0); assert E.cnt(2)==1 and f==0 and c==E.cnt(3)
ids=[1]
for j in range(nextra):
    ne=bytearray(e1); struct.pack_into('<H',ne,8,E.cnt(9)); struct.pack_into('<Q',ne,0x18,E.cnt(17))
    b[9]+=struct.pack('<BBBBHH',nmf,nvf,x1,x2,E.cnt(10),E.cnt(11)); b[10]+=bytes(b[10][8*fmf:8*(fmf+nmf)]); b[11]+=bytes(b[11][4*fvf:4*(fvf+nvf)]); b[17]+=bytes(b[17][8*lod:8*(lod+nl)])
    ids.append(E.cnt(3)); b[3]+=ne
struct.pack_into('<H',b[2],6,c+nextra)
open(OUT+"/_tmp.fmdl","wb").write(E.bytes()); F=fmdl.Fmdl(OUT+'/_tmp.fmdl'); M=sp.read_mesh(F,1); F0=fmdl.Fmdl(SRC)
new={}; chk=[]
for k,mi in enumerate(ids):
    a,z=cuts[k],cuts[k+1]; nc=z-a; fs=C['F']; sel=(fs[:,0]>=a)&(fs[:,0]<z); Fc=fs[sel]-a; assert Fc.min()>=0 and Fc.max()<nc
    streams=[]
    for si,st in enumerate(M['streams']):
        raw=np.zeros((nc,st['stride']),np.uint8); raw[:]=st['raw'][0]; streams.append(dict(st,raw=raw,moff=10**9+mi*10+si))
    def put(usage,val):
        vf=[v for v in M['vfs'] if v['usage']==usage][0]; streams[vf['s']]['raw'][:,vf['voff']:vf['voff']+sp.SIZE[vf['fmt']]]=sp.encode(vf,val)
    W=C['W'][a:z]; wq=np.rint(W*255).astype(int); wq[np.arange(nc),wq.argmax(1)]+=255-wq.sum(1); assert (wq>=0).all() and (wq.sum(1)==255).all()
    put(0,C['V'][a:z]); put(2,np.hstack([C['N'][a:z],np.ones((nc,1))])); put(14,C['T'][a:z]); put(3,C['C'][a:z]); put(1,wq.astype(float)); put(7,np.tile([0,1,2,3],(nc,1)).astype(float)); put(8,C['UV'][a:z])
    new[mi]=(nc,Fc,streams); chk.append((mi,a,z,Fc,wq))
out=sp.rebuild(F,new); open(OUT+'/hair_high.fmdl','wb').write(out); os.remove(OUT+'/_tmp.fmdl')
# ---- verificacion leyendo de nuevo
G=fmdl.Fmdl(OUT+'/hair_high.fmdl'); ok=True
for m in (0,2,3,4):
    x=sp.read_mesh(F0,m); y=sp.read_mesh(G,m); same=x['nvert']==y['nvert'] and all((p['raw']==q['raw']).all() for p,q in zip(x['streams'],y['streams'])) and (x['faces']==y['faces']).all() and G.d[y['entry']:y['entry']+10]==F0.d[x['entry']:x['entry']+10]
    print('  malla %d original: %d vertices, %d caras, identica: %s'%(m,y['nvert'],len(y['faces']),same)); ok&=bool(same)
tv=tf=0
for mi,a,z,Fc,wq in chk:
    y=sp.read_mesh(G,mi); A={vf['usage']:sp.decode(vf,sp.get_attr(y,vf)) for vf in y['vfs']}; mat,grp=struct.unpack_from('<HH',G.d,y['entry']+4)
    e=np.abs(A[0]-C['V'][a:z]).max(); eu=(np.abs(A[8]-C['UV'][a:z])*1024).max()
    good=e<1e-6 and eu<0.6 and (A[1].sum(1)==255).all() and mat==1 and grp==1 and len(G.groups[grp])>=3 and y['faces'].max()<y['nvert'] and len(y['faces'])==len(Fc) and (y['faces']==Fc).all() and (A[1][:,3]==0).all()
    print('  malla %d hebras: %d vertices, %d caras, material %d, grupo de huesos %d | error posicion %.1g m, UV %.2f texeles -> %s'%(mi,y['nvert'],len(y['faces']),mat,grp,e,eu,'bien' if good else 'MAL')); ok&=bool(good); tv+=y['nvert']; tf+=len(y['faces'])
mm=fmdl.meshes(G); print('  mallas:',[(x['nvert'],len(x['faces']),x['mat']) for x in mm]); print('  hebras: %d vertices, %d triangulos en %d mallas'%(tv,tf,len(chk)))
ok&=G.strings==F0.strings and G.bones==F0.bones and G.groups==F0.groups
E2=fed.Fed(out); E0=fed.Fed(open(SRC,"rb").read()); ok&=all(E2.b0[t]==E0.b0[t] for t in (0,1,4,5,6,7,8,12,13,16,18,20))
# ---- fpk
src='/mnt/user-data/uploads/7511/#Win/face.fpk'; f=fpk_edit.read(open(src,'rb').read())
for e_ in f['ents']:
    if e_[0].endswith('hair_high.fmdl'): fpk_edit.put(f,e_[0],out)
blob=fpk_edit.write(f); open(OUT+'/face.fpk','wb').write(blob); g=fpk_edit.read(blob); f0=fpk_edit.read(open(src,'rb').read())
for a_,b_ in zip(f0['ents'],g['ents']):
    print('  fpk',b_[0],len(b_[1]),'igual al original' if a_[1]==b_[1] else 'cambiado'); ok&=(a_[1]==b_[1])!=b_[0].endswith('hair_high.fmdl')
ok&=fpk_edit.write(fpk_edit.read(open(src,'rb').read()))==open(src,'rb').read()
print('face.fpk',len(blob),'bytes; hair_high.fmdl',len(out),'bytes |','TODO OK' if ok else 'REVISAR')
