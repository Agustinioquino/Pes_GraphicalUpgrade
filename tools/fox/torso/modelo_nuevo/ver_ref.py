import sys, numpy as np
R="/home/user/Pes_GraphicalUpgrade/tools/fox"; sys.path[:0]=[R+"/torso/escultura",R]
import render_soft as RS
from PIL import Image, ImageDraw, ImageFont
out=sys.argv[1]; fil=[]; SK=(0.80,0.60,0.50); tam=(560,800)
for f in sys.argv[2:]:
    d=np.load(f); P=d["P"].astype(float); T=d["T"]; N=RS.normales(P,T)
    c=P-P.mean(0); 
    if (N*c).sum(1).mean()<0: T=T[:,::-1]; N=-N
    fil.append(np.concatenate([RS.dibujar([(P,T,SK,N)],y,centro=(0,1.28,0.03),alto=0.80,tam=tam) for y in (0,35,90,145,180)],1))
img=Image.fromarray((np.concatenate(fil,0)*255).astype(np.uint8)); dr=ImageDraw.Draw(img); f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",20)
for i,nm in enumerate(sys.argv[2:]): dr.text((10,i*tam[1]+8),nm.split("/")[-1],font=f,fill=(255,255,255))
img.save(out)
