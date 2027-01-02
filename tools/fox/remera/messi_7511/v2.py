import sys; sys.path.insert(0,'/home/user/m7511/w'); from vista import *
B='/home/user/ropa/base/body/cuerpo_u_1.fmdl'
SK=(205,150,120); SH=(150,200,235); SL=(240,240,240); BD=(250,200,0)
body=parts_of(B,SK,skip_mesh=(0,))
rows=[];labels=[];k=0
for sl,nm in [('sleeve_short_cap_001','cinta capitan'),('sleeve_short_001','manga 001'),('sleeve_short_002','manga 002')]:
  for src,tag in [('/home/user/m7511/raw/7511/','ANTES'),('/home/user/m7511/out/','AHORA')]:
    P=body+parts_of(src+'nocloth/#Win/shirt_out.fmdl',SH)+parts_of(src+'nocloth/#Win/'+sl+'.fmdl',SL,band_color=BD)
    r=[render(P,-1.2,0,(0.27,1.38,0.0),2000,W=420,H=420),render(P,1.2+3.14159,0.0,(0.27,1.38,0.0),2000,W=420,H=420),render(P,-0.5,0.5,(0.2,1.40,0.0),1500,W=420,H=420),render(P,3.14159,0.2,(0.2,1.40,0.0),1500,W=420,H=420)]
    rows.append(r); labels.append((5,k*420+5,tag+' '+nm+': afuera | adentro | sisa de frente | sisa de atras')); k+=1
sheet(rows,labels,'/home/user/m7511/w/v_comp.png')
