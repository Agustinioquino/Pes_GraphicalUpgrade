import sys,numpy as np
H='/home/user/Pes_GraphicalUpgrade/tools/fox/piernas'; sys.path[:0]=[H,H+'/..',H+'/../..',H+'/../../torsobody']
from ftex import Ftex; import make_texture_pack as MTP
from scipy.ndimage import gaussian_filter as gf
from PIL import Image
f=Ftex(open('modelo/tex_juego/thigh_nrm.ftex','rb').read()); a=MTP.decode(f).astype(np.float32); a=a/255 if a.max()>1.5 else a
print('canales medios',a.reshape(-1,a.shape[-1]).mean(0),a.shape); np.save('/home/user/w/piernas3012/nrm_vivo.npy',(a[...,:2]*255).astype(np.uint8))
b=np.load('tex_thigh_nrm.npy').astype(np.float32)[...,:2]/255; a=a[...,:2]
import sys as s
def est(im,mmu,mmv,win,nom):
    r0,r1,c0,c1=win; x=(im[r0:r1,c0:c1]*2-1)
    o=[]
    for lo,hi in((0,1.2),(1.2,3),(3,8)):
        g=lambda mm:np.stack([gf(x[...,k],(mm/2.5/mmv,mm/2.5/mmu)) for k in(0,1)],-1) if mm>0 else x
        d=g(lo)-g(hi); o.append('%.3f/%.3f'%(d[...,0].std(),d[...,1].std()))
    print('%-26s inclinacion media por banda <1.2 | 1.2-3 | 3-8 mm:'%nom,' '.join(o))
R=[(532,1679,1065,1761),(2662,3563,1310,1802),(737,1884,696,1351)]
for n,w in zip(('Konami muslo','Konami canilla','Konami muslo afuera'),R): est(b,.28,.14,w,n)
for r in range(200,4096,600):
    for c in (400,1400): est(a,.214,.214,(r,min(r+500,4096),c,c+500),'nueva f%d c%d'%(r,c))
