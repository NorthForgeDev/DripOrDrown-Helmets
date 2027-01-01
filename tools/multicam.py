"""MultiCam with the colors of the game's own T20 and T30 The sheet comes from a faded shirt; its shapes stay, its greens, browns and overall saturation are brought back."""
import numpy as np
def fix(x,green=1.45,brown=1.35,warm=1.12,add=5.,light=.92):
    """x: colors 0-255 (the sheet as it was used before)"""
    R,G,B=x[...,0],x[...,1],x[...,2]; l=.3*R+.59*G+.11*B; p=R-G; q=(R+G)/2-B; m=8.
    w=np.clip((l-45)/20,0,1); h=np.clip((118-l)/14,0,1); d=p-m                              # w: not the dark brown strokes, h: not the light strokes
    g=np.clip(-(d)/9,0,1)*w*h; p=p+d*(np.where(d<0,green,brown)-1)*w*h; q=q*(1+w*(warm-1))+add*w-7*g
    l=l*light*(1-.06*g); S=l+.145*p+.11*q; return np.clip(np.stack([S+p/2,S-p/2,S-q],-1),0,255)
