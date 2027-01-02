# Arma el hair_high.fmdl del Messi del juego con hebras reales: la malla 0 (tarjetas) se reemplaza por hebras; si no entran en
# una malla (65000 vertices) se agregan mallas iguales (mismo material, formato y huesos) con su entrada de grupo de mallas.
# build2.py strands.npz salida_dir
import sys, struct, os, zlib, numpy as np
sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/crowd'); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import fmdl, fpk_edit, subdividir_publico as sp, fed
SRC='/tmp/mr/orig/hair_high.fmdl'; FPK='/mnt/project-files/pelo/messi_7511_juego/_win_face.fpk'; OUT=sys.argv[2]; os.makedirs(OUT,exist_ok=True)
C=np.load(sys.argv[1]); sid=C['sid']; nv=len(C['V']); MAXV=65000; MI=0
cuts=[0]
while cuts[-1]<nv:
    e=min(cuts[-1]+MAXV,nv)
    if e<nv:
        while sid[e]==sid[e-1]: e-=1
    cuts.append(e)
nextra=len(cuts)-2
E=fed.Fed(open(SRC,'rb').read()); b=E.b0
e1=bytes(b[3][0x30*MI:0x30*MI+0x30]); fidx=struct.unpack_from('<H',e1,8)[0]; lod=struct.unpack_from('<Q',e1,0x18)[0]
nmf,nvf,x1,x2,fmf,fvf=struct.unpack_from('<BBBBHH',b[9],8*fidx); nl=struct.unpack_from('<I',b[16],0)[0]
ids=[MI]
if nextra:
    g2=[i for i in range(E.cnt(2)) if struct.unpack_from('<IHHHH',b[2],32*i)[2]>0 and struct.unpack_from('<IHHHH',b[2],32*i)[3]==MI][0]
    first=E.cnt(3)
    for j in range(nextra):
        ne=bytearray(e1); struct.pack_into('<H',ne,8,E.cnt(9)); struct.pack_into('<Q',ne,0x18,E.cnt(17))
        b[9]+=struct.pack('<BBBBHH',nmf,nvf,x1,x2,E.cnt(10),E.cnt(11)); b[10]+=bytes(b[10][8*fmf:8*(fmf+nmf)]); b[11]+=bytes(b[11][4*fvf:4*(fvf+nvf)]); b[17]+=bytes(b[17][8*lod:8*(lod+nl)])
        ids.append(E.cnt(3)); b[3]+=ne
    ng=bytearray(b[2][32*g2:32*g2+32]); struct.pack_into('<HH',ng,6,nextra,first); b[2]+=ng       # otra entrada del mismo grupo de mallas
open(OUT+'/_tmp.fmdl','wb').write(E.bytes()); F=fmdl.Fmdl(OUT+'/_tmp.fmdl'); M=sp.read_mesh(F,MI); F0=fmdl.Fmdl(SRC)
new={}; chk=[]
for k,mi in enumerate(ids):
    a,z=cuts[k],cuts[k+1]; nc=z-a; fs=C['F']; sel=(fs[:,0]>=a)&(fs[:,0]<z); Fc=fs[sel]-a; assert Fc.min()>=0 and Fc.max()<nc
    streams=[]
    for si,st in enumerate(M['streams']):
        raw=np.zeros((nc,st['stride']),np.uint8); raw[:]=st['raw'][0]; streams.append(dict(st,raw=raw,moff=10**9+mi*10+si))
    def put(usage,val):
        vf=[v for v in M['vfs'] if v['usage']==usage][0]; streams[vf['s']]['raw'][:,vf['voff']:vf['voff']+sp.SIZE[vf['fmt']]]=sp.encode(vf,val)
    # pesos: los 4 huesos que mas pesan, suma 255
    W=C['W'][a:z]; o=np.argsort(-W,1)[:,:4]; w4=np.take_along_axis(W,o,1); w4/=w4.sum(1,keepdims=True); wq=np.rint(w4*255).astype(int); wq[:,0]+=255-wq.sum(1); o=np.where(wq>0,o,0)
    assert (wq>=0).all() and (wq.sum(1)==255).all()
    put(0,C['V'][a:z]); put(2,np.hstack([C['N'][a:z],np.ones((nc,1))])); put(14,C['T'][a:z]); put(3,C['C'][a:z]); put(1,wq.astype(float)); put(7,o.astype(float)); put(8,C['UV'][a:z]); put(9,C['UV2'][a:z])
    new[mi]=(nc,Fc,streams); chk.append((mi,a,z,Fc))
out=sp.rebuild(F,new); open(OUT+'/hair_high.fmdl','wb').write(out); os.remove(OUT+'/_tmp.fmdl')
G=fmdl.Fmdl(OUT+'/hair_high.fmdl'); ok=True
for m in (1,2,3):
    x=sp.read_mesh(F0,m); y=sp.read_mesh(G,m); same=x['nvert']==y['nvert'] and all((p['raw']==q['raw']).all() for p,q in zip(x['streams'],y['streams'])) and (x['faces']==y['faces']).all() and G.d[y['entry']:y['entry']+10]==F0.d[x['entry']:x['entry']+10]
    print('  malla %d original: %d vertices, %d caras, identica: %s'%(m,y['nvert'],len(y['faces']),same)); ok&=bool(same)
tv=tf=0
for mi,a,z,Fc in chk:
    y=sp.read_mesh(G,mi); A={vf['usage']:sp.decode(vf,sp.get_attr(y,vf)) for vf in y['vfs']}; mat,grp=struct.unpack_from('<HH',G.d,y['entry']+4)
    e=np.abs(A[0]-C['V'][a:z]).max(); eu=(np.abs(A[8]-C['UV'][a:z])*2048).max(); e2=(np.abs(A[9]-C['UV2'][a:z])*2048).max()
    good=e<1e-6 and eu<1.1 and e2<1.1 and (A[1].sum(1)==255).all() and mat==0 and grp==0 and A[7].max()<len(G.groups[grp]) and y['faces'].max()<y['nvert'] and (y['faces']==Fc).all()
    print('  malla %d hebras: %d vertices, %d caras | error posicion %.1g m, UV %.2f y %.2f texeles -> %s'%(mi,y['nvert'],len(y['faces']),e,eu,e2,'bien' if good else 'MAL')); ok&=bool(good); tv+=y['nvert']; tf+=len(y['faces'])
print('  mallas:',[(x['nvert'],len(x['faces']),x['mat']) for x in fmdl.meshes(G)]); print('  hebras: %d vertices, %d triangulos en %d mallas'%(tv,tf,len(chk)))
ok&=G.strings==F0.strings and G.bones==F0.bones and G.groups==F0.groups
E2=fed.Fed(out); E0=fed.Fed(open(SRC,'rb').read()); ok&=all(E2.b0[t]==E0.b0[t] for t in (0,1,4,5,6,7,8,12,13,16,18,20))
f=fpk_edit.read(open(FPK,'rb').read())
for e_ in f['ents']:
    if e_[0].endswith('hair_high.fmdl'): fpk_edit.put(f,e_[0],out)
blob=fpk_edit.write(f); open(OUT+'/face.fpk','wb').write(blob); g=fpk_edit.read(blob); f0=fpk_edit.read(open(FPK,'rb').read())
for a_,b_ in zip(f0['ents'],g['ents']): ok&=(a_[1]==b_[1])!=b_[0].endswith('hair_high.fmdl')
ok&=fpk_edit.write(fpk_edit.read(open(FPK,'rb').read()))==open(FPK,'rb').read()
print('face.fpk %d bytes CRC %08X; hair_high.fmdl %d bytes |'%(len(blob),zlib.crc32(blob),len(out)),'TODO OK' if ok else 'REVISAR')
