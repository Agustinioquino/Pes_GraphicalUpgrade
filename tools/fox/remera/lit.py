import sys,numpy as np; from PIL import Image
def lit(path,box=None,L=(-0.5,-0.5,0.7)):
    a=np.asarray(Image.open(path).convert('RGBA')).astype(np.float32)/255
    if box: a=a[box[1]:box[3],box[0]:box[2]]
    x=a[...,3]*2-1; y=a[...,1]*2-1; z=np.sqrt(np.clip(1-x*x-y*y,0,1))
    L=np.array(L)/np.linalg.norm(L); s=np.clip(x*L[0]+y*L[1]+z*L[2],0,1)
    return (s*255).astype(np.uint8)
if __name__=='__main__':
    box=tuple(int(v) for v in sys.argv[3].split(',')) if len(sys.argv)>3 else None
    ims=[lit(p,box) for p in sys.argv[1].split('+')]
    Image.fromarray(np.concatenate(ims,1)).save(sys.argv[2])
