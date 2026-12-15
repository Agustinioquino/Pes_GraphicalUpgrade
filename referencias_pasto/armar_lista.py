import json
H='. En la página está el HDR gratis: ahí se mide la relación real entre sol y sombra'
PH=[
# id, dist, luz, titulo, mide
('noon_grass','media','sol alto','Césped al mediodía','Color base del pasto con sol alto y cielo limpio; sombras cortas'),
('symmetrical_garden','media','sol alto','Jardín con césped y sol alto','Pasto cortado con sol casi vertical: brillo, saturación, sombra de arbustos'),
('quadrangle_sunny','media','sol alto','Patio con césped y sol','Pasto de jardín con sol directo y sombra de setos: contraste sol / sombra'),
('limpopo_golf_course','media','sol alto','Campo de golf (Limpopo)','Césped cuidado con sol y nubes: color y brillo a pocos metros'),
('greenwich_park','lejos','sol alto','Greenwich Park','Pasto en loma con sol de costado: cómo cambia el tono con la pendiente'),
('orlando_stadium','lejos','sol alto','Estadio de Orlando (Sudáfrica) desde el campo','Cancha de estadio con sol velado: color del pasto y línea de cal'),
('eilenriede_park','lejos','sol alto','Parque Eilenriede','Pradera grande con sol suave de otoño: tono del pasto lejos'),
('je_gray_park','media','contraluz','Parque J. E. Gray','Pasto con el sol de frente: puntas claras y lado en sombra de cada mata'),
('meadow_2','media','contraluz','Pradera con sol de frente','Pasto alto a contraluz: puntas claras, sombra entre hojas'),
('ballawley_park','media','contraluz','Parque Ballawley','Sombras largas de árboles sobre el césped, sol de frente'),
('hochsal_field','lejos','contraluz','Campo de Hochsal','Sol bajo de frente: halo y brillo rasante sobre el pasto'),
('spruit_sunrise','media','sol bajo','Amanecer sobre pasto','Sol rasante dorado: color cálido, sombras muy largas, puntas encendidas'),
('stadium_01','lejos','sol bajo','Estadio con franjas de corte, atardecer','Franjas claras y oscuras según la dirección del corte, con sol bajo'),
('golf_course_sunrise','lejos','sol bajo','Campo de golf al amanecer','Pasto seco con sol bajo: tono cálido, sombras largas'),
('sunset_fairway','lejos','sol bajo','Fairway en el crepúsculo','Pasto casi sin luz directa, cielo violeta: color en penumbra'),
('suburban_football_field','lejos','nublado','Cancha de barrio nublada (Polonia)','Cancha sin sol: color difuso, contraste bajo (EV 12, 5400 K)'),
('suburban_soccer_park','lejos','nublado','Parque con canchas, nublado','Pasto bajo nubes de tormenta: color difuso'),
('lythwood_field','lejos','nublado','Campo de Lythwood','Franjas de corte visibles aun sin sol: cuánto se notan con luz difusa'),
('residential_garden','media','nublado','Jardín nublado','Césped con cielo cubierto: color sin sombras duras'),
('steinbach_field','lejos','nublado','Campo de Steinbach','Pasto lejos con cielo cubierto: pérdida de contraste con la distancia'),
('moonlit_golf','lejos','noche','Golf con luz de luna','Pasto de noche: franjas de corte con luz muy baja'),
]
TX=[
('leafy_grass','textures','cerca','nublado','Textura escaneada: pasto con hojas','Vista desde arriba: variación de color hoja a hoja, sin sombra. Mapas PBR en la página'),
('sparse_grass','textures','cerca','nublado','Textura escaneada: pasto ralo','Pasto ralo con tierra desde arriba: albedo sin sombra. Mapas PBR en la página'),
('grass_medium_01','models','cerca','estudio','Modelo escaneado: mata de pasto mediana','Forma, ancho y curvatura de las hojas (render de modelo, no foto)'),
('grass_medium_02','models','cerca','estudio','Modelo escaneado: mata de pasto mediana 2','Forma y densidad de una mata (render de modelo, no foto)'),
('grass_bermuda_01','models','cerca','estudio','Modelo escaneado: pasto bermuda','Hoja de bermuda (pasto de cancha): forma y color (render de modelo, no foto)'),
]
out=[]
for k,d,l,t,m in PH:
    out.append(dict(id=k,fuente='Poly Haven',titulo=t,autor='Poly Haven',fecha='',licencia='CC0',pagina='https://polyhaven.com/a/'+k,url='https://cdn.polyhaven.com/asset_img/primary/%s.png?height=1000&format=jpg'%k,archivo=k+'.jpg',distancia=d,luz=l,mide=m+H))
for k,_,d,l,t,m in TX:
    out.append(dict(id=k,fuente='Poly Haven',titulo=t,autor='Poly Haven',fecha='',licencia='CC0',pagina='https://polyhaven.com/a/'+k,url='https://cdn.polyhaven.com/asset_img/primary/%s.png?height=1000&format=jpg'%k,archivo=k+'.jpg',distancia=d,luz=l,mide=m))

import hashlib,urllib.parse,re as _re
def clean(s): return _re.sub(r'\s+',' ',_re.sub('<[^>]+>','',s or '')).strip()
def wmurl(title,w):
    n=title[5:].replace(' ','_');h=hashlib.md5(n.encode()).hexdigest();q=urllib.parse.quote(n)
    if w>1280: return 'https://upload.wikimedia.org/wikipedia/commons/thumb/%s/%s/%s/1280px-%s'%(h[0],h[:2],q,q)
    return 'https://upload.wikimedia.org/wikipedia/commons/%s/%s/%s'%(h[0],h[:2],q)
A={
0:('cerca','contraluz','Brillo de puntas y borde translúcido de la hoja (luz que atraviesa)','Hojas a contraluz, fondo oscuro'),
1:('media','contraluz','Halo de puntas con sol bajo; cuánto se aclara el pasto frente al sol','Pastizal a contraluz al amanecer (Yellowstone)'),
2:('cerca','sol bajo','Rocío: brillo especular en gotas, color de hoja mojada','Hojas con gotas de rocío'),
3:('lejos','sombra tribuna','Contraste sol / sombra de tribuna sobre la cancha; franjas de corte','Cancha de estadio (Cardiff) durante un partido'),
4:('cerca','sol alto','Color base de la hoja y variación entre hojas (macro)','Macro de pasto común de jardín'),
6:('cerca','contraluz','Puntas brillantes con rocío y sol de frente','Pasto con rocío, luz de mañana'),
7:('cerca','sol alto','Densidad y orientación de hojas; sombra entre hojas','Pasto de cerca'),
8:('media','sol alto','Línea de cal sobre el pasto: borde, ancho, cuánto deja ver el verde','Líneas blancas pintadas sobre pasto de fútbol'),
9:('media','noche','Pasto bajo luces de estadio: color, brillo especular, sombras múltiples de jugadores','Partido de noche visto desde la banda'),
10:('lejos','sol alto','Pasto amateur lejos: tono, desgaste, cielo','Cancha de barrio con colinas al fondo (Dorking)'),
11:('lejos','sol alto','Cancha entera: diferencia de color entre franjas de corte','Cancha de fútbol'),
12:('cerca','sol alto','Hoja individual: nervadura, translucidez, ancho','Hojas de pasto muy de cerca'),
13:('cerca','sol alto','Microdetalle y altura de hojas (OJO: foto HDR tonemapeada, no usar para color)','Textura de pasto HDR'),
14:('cerca','nublado','Hojas sin sombra dura: color difuso de referencia','Macro de pasto en alta resolución'),
15:('lejos','sombra tribuna','Cancha de primera división con franjas de corte y sombra de tribuna','Stamford Bridge vacío'),
16:('media','sol bajo','Pasto con sol rasante del atardecer: color cálido, sombras largas','Pasto al atardecer'),
17:('cerca','contraluz','Contraluz fuerte con sol en cuadro: puntas quemadas, flare','Atardecer visto entre el pasto'),
18:('lejos','noche','Cancha iluminada vista desde arriba: brillo parejo de los focos, franjas','Estadio de noche desde el aire (Salford)'),
19:('lejos','sol alto','Cancha de estadio de día, color y franjas','Cancha del Woodlands Stadium'),
20:('cerca','sol alto','Pelota sobre el pasto: sombra de contacto y cuánto se hunde la pelota en las hojas','Pelota Adidas sobre césped'),
21:('lejos','sombra tribuna','Partido de día con media cancha a la sombra: contraste sol / sombra','Partido en el Championship Soccer Stadium (Irvine)'),
22:('media','noche','Pasto bajo lámparas de crecimiento (luz amarilla de sodio): cómo cambia el color','Lámparas sobre la cancha del Tottenham'),
23:('lejos','noche','Partido de noche en estadio, panorámica: color del pasto con focos, franjas','Wisła Kraków - Zagłębie (2022), panorámica'),
25:('cerca','sol alto','Pelota y pasto: sombra dura con sol','Pelota sobre pasto'),
26:('lejos','sol alto','Estadio de día con sol: brillo y saturación del pasto lejos','Estadio en día de sol (Euro Sub 17 2017)'),
28:('lejos','noche','Niebla con focos de estadio: cómo se lava el contraste del pasto lejos','Niebla entrando con luces de estadio (LSU)'),
29:('lejos','sombra tribuna','Cancha con sombra de tribuna y franjas, vista alta','Cancha de Twickenham'),
30:('lejos','noche','Estadio iluminado: color del pasto bajo focos LED, brillo parejo','Volksparkstadion Hamburgo iluminado'),
}
wm=json.load(open('wm.json'))
for i,x in enumerate(wm):
    if i not in A: continue
    d,l,m,t=A[i]
    out.append(dict(id='wm%02d'%i,fuente='Wikimedia Commons',titulo=t,autor=clean(x['artist'])[:60],fecha=clean(x['date'])[:10],licencia=x['lic'],pagina=x['page'],url=wmurl(x['title'],x['w']),archivo='wm%02d.jpg'%i,distancia=d,luz=l,mide=m))
out+=json.load(open('us.json'))
open('out/fotos.js','w').write('window.FOTOS='+json.dumps(out,ensure_ascii=False,indent=0)+';\n')
print(len(out))
