# (21/12 noche, Agustin: "mejora la prueba del viento ... efectos de sudor cambios de luz") guion de la prueba de viento por etapas: lo leen
# la fisica (fisica35.py, PRUEBA37=1) y el video (fisica35_video.py), asi los titulos, el viento y el sol coinciden. 9 segundos.
import numpy as np
T=np.array([0,1.0,1.5,2.5,3.0,4.0,4.5,6.8,7.1,9.0]); V=np.array([0,0,3,3,7,7,12,12,0,0.0])      # segundos -> m/s
TD=np.array([0,5.4,6.2,9.0]); D=np.array([-35,-35,55,55.0])                                       # de donde sopla (grados); cambia de lado a los 5.4 s
def vel(t): return float(np.interp(t,T,V))
def direccion(t): return float(np.interp(t,TD,D))
def texto(t):
    e='quieto' if t<1 else 'brisa' if t<2.5 else 'viento' if t<4.0 else 'viento fuerte' if t<5.4 else 'cambia de lado' if t<6.9 else 'se corta: vuelve al peinado'
    return '%s  %.0f km/h'%(e,vel(t)*3.6)
def sol(t):
    """angulo y altura del sol: da media vuelta y baja, para ver la luz correr por el pelo, la piel y el sudor"""
    s=min(max(t/9.0,0),1); s=s*s*(3-2*s); return -70+170*s,48-34*s
def sudor(t): return float(np.interp(t,[0,1,7,9],[0.25,0.3,0.9,0.95]))
