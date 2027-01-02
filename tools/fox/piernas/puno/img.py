from puno import *
sys.path.insert(0,R+'/manos'); import render as RD
from PIL import Image,ImageDraw,ImageFont
G=(92,150,48); SK=(.62,.45,.36); SO=(.10,.13,.26)
def parte(X,P,col,lo,hi):
    F=X['F'];F=F[(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])]; F=F[(P[F][:,:,0]>0).all(1)&(P[F][:,:,1]<hi).all(1)&(P[F][:,:,1]>lo).all(1)]
    return (P,F,X['N'],np.tile(np.array(col),(len(P),1)))
f=lambda s:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',s)
S=520; rows=[]
V={'short':[(-.45,-.62,-1),(1,-.55,.35)],'middle':[(-.45,-.62,-1),(1,-.55,.35)]}
W=4*S+50; H=70+2*(S+44); out=Image.new('RGB',(W,H),(24,25,28)); d=ImageDraw.Draw(out)
d.text((12,8),'Puño de las medias: el hueco por donde se veía el pasto (verde)',font=f(26),fill=(245,245,245)); d.text((12,42),'Modelos del juego dibujados fuera del juego, no es una captura. Pierna fina, el peor caso.',font=f(16),fill=(190,190,190))
for r,(n,top) in enumerate((('short',.3075),('middle',.4937))):
    L=load(O+'thigh_%s.fmdl'%n); LP=L['P']+var(n)[1,:,:3]; y=70+r*(S+44); k=0
    for vi,dv in enumerate(V[n]):
        for et,dr in(('ANTES',O),('AHORA','out/')):
            X=load(dr+'socks_%s.fmdl'%n); q=X['P'][(X['P'][:,0]>0)&(X['P'][:,1]>top-.03)].mean(0); q[1]=top-.012
            Rm=RD.look((dv[0],dv[1],-dv[2]) if 0 else dv)
            im,_,_=RD.render([parte(X,X['P'],SO,.0,9),parte(L,LP,SK,.2,top+.2)],Rm,size=S,center=Rm@q,scale=S/.155,bg=G)
            x=10+k*(S+10); out.paste(im,(x,y+36)); d.text((x+4,y+8),'%s, media %s'%(et,'corta' if n=='short' else 'normal'),font=f(18),fill=(255,190,90) if et=='ANTES' else (140,225,140)); k+=1
out.save('puno.png'); print(out.size)
