"""(22/12 q6o44g, Agustin 04:58 local: "ok ahora tratemos pasar todo al juego") Texturas de la cara v41 aprobada en el formato del juego (ftex BC7 con mips).
  texturas_juego41.py carpeta_png carpeta_ftex_originales iris_1024.png iris_plantilla.ftex salida [bsm nrm srm iris]
carpeta_png: F.png (color, tono40.py), face_nrm_v35.png, face_srm_v35.png. Lo que la vista previa le hace al color al cargar (sin_moreton) y al iris
(IRISK / IRISPISO: piso castano) queda horneado. Alfa del color, canal B y alfa del normal: los del juego. Relee cada archivo y mide el error."""
import sys,os,numpy as np; AQ=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQ,AQ+'/../../ojos']
import ftexio; from PIL import Image
PNG,ORI,IR,IRT,OUT=sys.argv[1:6]; que=sys.argv[6:] or ['bsm','nrm','srm','iris']; os.makedirs(OUT,exist_ok=True); L=lambda p:np.asarray(Image.open(p).convert('RGBA')).copy()
def guardar(tpl,im,nom,gama=2.2,misma_cara=False):
    f,_=ftexio.load(tpl); ftexio.save(f,im,OUT+'/'+nom,fmt=11,mipcount=len(f.mips),gama=gama,id_de=f if misma_cara else None); g,b=ftexio.load(OUT+'/'+nom); e=np.abs(b.astype(int)-im.astype(int)).reshape(-1,4).mean(0); Image.fromarray(np.dstack([im[...,:3],np.full(im.shape[:2],255,np.uint8)])).save(OUT+'/'+nom.replace('.ftex','_ver.png'),compress_level=3)
    h0,h1=open(tpl,'rb').read(0x20),open(OUT+'/'+nom,'rb').read(0x20); assert (g.w,g.h,len(g.mips))==(f.w,f.h,len(f.mips)) and h0[0x10:0x20]==h1[0x10:0x20],(h0.hex(),h1.hex()); print('%s: error medio al releer %s, %d mips, encabezado igual'%(nom,e.round(2),len(g.mips)))
T=lambda n:ORI+'/sourceimages_windx11_%s.ftex'%n
if 'bsm' in que:
    import prev4,cv2; im=L(PNG+'/F.png'); a=ftexio.load(T('face_bsm_alp'))[1][...,3]; print('alfa: distinto del original en %.2f %%'%(100*(abs(im[...,3].astype(int)-a)>2).mean())); im=prev4.sin_moreton(im,1.0)
    # borde de abajo del cuello: vuelve de a poco al tono de la textura del juego (el del resto del cuerpo), para que no se marque la union
    v=np.clip(((np.arange(im.shape[0])+0.5)/im.shape[0]-0.90)/0.085,0,1); v=(v*v*(3-2*v))[:,None,None].astype(np.float32); lab=lambda q:cv2.cvtColor(q[...,:3].astype(np.float32)/255,cv2.COLOR_RGB2LAB); g=lambda q:cv2.GaussianBlur(cv2.resize(q,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA),(0,0),8)
    A,B=lab(im),lab(ftexio.load(T('face_bsm_alp'))[1]); A=A+v*cv2.resize(g(B)-g(A),A.shape[1::-1],interpolation=cv2.INTER_LINEAR); im[...,:3]=np.round(np.clip(cv2.cvtColor(A,cv2.COLOR_LAB2RGB),0,1)*255); guardar(T('face_bsm_alp'),im,'face_bsm_alp.ftex')
if 'nrm' in que:
    im=L(PNG+'/face_nrm_v35.png'); im[...,2]=0; im[...,3]=255; guardar(T('face_nrm'),im,'face_nrm.ftex',1.0,True); assert ftexio.huella(ftexio.load(OUT+'/face_nrm.ftex')[0])==ftexio.huella(ftexio.load(T('face_nrm'))[0])=='966b8f46d9e7'; print('huella de la cara: igual (mapa propio y cejas guardadas siguen)')
if 'srm' in que: guardar(T('face_srm'),L(PNG+'/face_srm_v35.png'),'face_srm.ftex',1.0)
if 'iris' in que:
    im=L(IR); n=im.shape[0]; y,x=(np.mgrid[0:n,0:n]+0.5)/n-0.5; rho=np.hypot(x,y)/0.235; fin=np.clip((1.02-rho)/0.10,0,1); es=np.clip((rho-0.331)/0.0576,0,1)*fin      # se apaga en el limbo: la esclerotica no se toca
    c=(im[...,:3]/255.0)**2.2*(1+0.15*fin)[...,None]+es[...,None]*np.array([0.034,0.0200,0.0125]); im[...,:3]=np.round(255*np.clip(c,0,1)**(1/2.2)); guardar(IRT,im,'eye_color_sub_00_darkbrown.ftex')
