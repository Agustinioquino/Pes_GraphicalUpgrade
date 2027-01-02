import sys, numpy as np, texture2ddecoder as t2d
sys.path.insert(0,'/home/user/repo/tools'); from ftex import Ftex
from PIL import Image
def dec(path, mip=0):
    f=Ftex(open(path,'rb').read()); w,h=f.mip_size(mip); d=f.mips[mip]
    if f.fmt==11: b=t2d.decode_bc7(d,w,h)
    elif f.fmt==4: b=t2d.decode_bc3(d,w,h)
    elif f.fmt==2: b=t2d.decode_bc1(d,w,h)
    elif f.fmt==9: b=t2d.decode_bc5(d,w,h)
    elif f.fmt==0: return np.frombuffer(d,np.uint8).reshape(h,w,4)[...,[2,1,0,3]].copy()
    else: raise ValueError(f.fmt)
    a=np.frombuffer(b,np.uint8).reshape(h,w,4)[...,[2,1,0,3]]  # BGRA->RGBA
    return a.copy()
if __name__=='__main__':
    for p in sys.argv[1:]:
        a=dec(p); n=p.split('/')[-1].replace('.ftex','')+'_'+p.split('/')[0].split()[0]
        Image.fromarray(a).save('/home/user/ropa/tex/%s.png'%n); print(n,a.shape,a.reshape(-1,4).mean(0).round(1),a.reshape(-1,4).std(0).round(1))
