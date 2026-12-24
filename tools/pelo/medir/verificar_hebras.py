"""Revisa que en un face.fpk (o fmdl) no quede ninguna TARJETA de pelo dibujandose: por malla, material, triangulos que dibujan y ancho de cinta.
Tarjeta = tira ancha (milimetros) con muchos pelos pintados en una textura con alfa. Hebra = cinta de un solo pelo (micras) con UV en un punto opaco.
Uso: python3 verificar_hebras.py face.fpk"""
import sys,os,io,struct,tempfile,numpy as np
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../..'); sys.path[:0]=[R+'/tools/fox',R+'/tools/crowd']
import fmdl,fpk_edit,subdividir_publico as sp
def mallas(ruta,nombre):
    G=fmdl.Fmdl(ruta); r=[]
    for mi in range(len(fmdl.meshes(G))):
        y=sp.read_mesh(G,mi); At={vf['usage']:sp.decode(vf,sp.get_attr(y,vf)) for vf in y['vfs']}; P=At[0][:,:3].astype(np.float64); F=y['faces'].reshape(-1,3).astype(int)
        A=P[F]; e=np.stack([np.linalg.norm(A[:,1]-A[:,0],axis=1),np.linalg.norm(A[:,2]-A[:,1],axis=1),np.linalg.norm(A[:,0]-A[:,2],axis=1)],1)
        ar=0.5*np.linalg.norm(np.cross(A[:,1]-A[:,0],A[:,2]-A[:,0]),axis=1); viva=ar>1e-14; an=2*ar/np.maximum(e.max(1),1e-9)*1000       # alto del triangulo sobre su lado largo = ancho de la cinta (mm)
        uv=At[8][F] if 8 in At else None; duv=np.ptp(uv,axis=1).max(1) if uv is not None else np.zeros(len(F))
        mat=struct.unpack_from('<H',G.d,y['entry']+4)[0]
        r.append((nombre,mi,mat,y['nvert'],len(F),int(viva.sum()),float(np.median(an[viva])) if viva.any() else 0.0,float(np.percentile(an[viva],99.9)) if viva.any() else 0.0,float(duv[viva].max()) if viva.any() else 0.0,3 in At and (np.rint(At[3][:,2])>0).mean()))
    return r
def main():
    f=fpk_edit.read(open(sys.argv[1],'rb').read()) if sys.argv[1].endswith('.fpk') else None; d=tempfile.mkdtemp(); print('archivo / malla / material / vertices / triangulos / dibujan / ancho mediano mm / ancho 99.9 % mm / UV que recorre / marcada como hebra')
    for n,dat in ([(e[0],bytes(e[1])) for e in f['ents']] if f else [(sys.argv[1],open(sys.argv[1],'rb').read())]):
        if not n.endswith('.fmdl'): print('  (otro)',n.split('/')[-1],len(dat)); continue
        q=d+'/x.fmdl'; open(q,'wb').write(dat); R_=mallas(q,n.split('/')[-1]); heb=[r for r in R_ if r[9]>0.99]
        if heb: print('  %s: %d mallas de hebras, %d triangulos, ancho mediano %.3f mm, 99.9 %% %.3f mm, UV %.4f'%(heb[0][0],len(heb),sum(r[5] for r in heb),np.median([r[6] for r in heb]),max(r[7] for r in heb),max(r[8] for r in heb)))
        for r in R_:
            if r[9]<=0.99: print('  %s malla %d mat %d: %d v, %d tri, dibujan %d, ancho %.2f / %.2f mm, UV %.3f'%(r[:9]))
main()
