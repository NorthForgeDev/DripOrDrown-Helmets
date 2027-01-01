"""Pictures that show the panels of a texture with their numbers.   parts.py <key> [n ...]
-> <work>/textures/_<key>__<n>_map.png     the brightened original, 1900 px, with panel outlines, numbers and a grid (coordinates as if 1024 px): this is the one to write a config from
-> <work>/textures/_<key>__<n>_number.png  every panel in a flat color with its number, for sheet.py <key> _where original number (where does it sit on the model?)
Prints the main colors of the cloth (for by_color) and the panels in centimetres. M = both halves share this place, a print is mirrored in the middle; w = only on the worn model; x2 = used by two equal pouches."""
import sys,colorsys,numpy as np
sys.dont_write_bytecode=True; 
from PIL import Image,ImageDraw,ImageFont
import piece
F=lambda s:ImageFont.truetype("arialbd.ttf",s)
def centre(own,i,N):
    """a point well inside panel i"""
    y,x=np.nonzero(own==i)
    if not len(y): return None
    k=np.argmin((y-y.mean())**2+(x-x.mean())**2); return x[k],y[k]
def run(key,n):
    t=piece.Tex(key,n,shade=False); N=t.N; own=np.where(t.real,t.own,0); tag="" if len(t.C["all"])==1 else f"__{n}"; lum=t.rgb.mean(-1); S=1900; z=S/N
    im=Image.fromarray((np.clip(t.rgb*np.clip(.55/max(np.percentile(lum[t.real],70),.01),1,6),0,1)*255).astype("uint8")).resize((S,S),Image.LANCZOS); e=(own!=np.roll(own,1,0))|(own!=np.roll(own,1,1)); im=Image.composite(Image.new("RGB",(S,S),(255,230,0)),im,Image.fromarray((e*255).astype("uint8")).resize((S,S),Image.BILINEAR)); d=ImageDraw.Draw(im,"RGBA")
    for v in range(0,1024,64):
        p=v*S/1024; d.line([(p,0),(p,S)],fill=(0,255,255,70)); d.line([(0,p),(S,p)],fill=(0,255,255,70)); [d.text((p+2,y),str(v),fill=(0,255,255),font=F(17)) for y in(0,S//2)]; [d.text((x,p+1),str(v),fill=(255,130,255),font=F(17)) for x in(0,S//2)]
    cen=[centre(own,i+1,N) for i in range(len(t.P))]; size=np.bincount(own.ravel(),minlength=len(t.P)+1)[1:]
    num=np.array([(0,0,0)]+[[int(255*c) for c in colorsys.hsv_to_rgb(i*.381966%1,.55,.55+.4*(i%3)/2)] for i in range(len(t.P))],np.uint8)[own]; ni=Image.fromarray(num).resize((2048,2048),Image.NEAREST); nd=ImageDraw.Draw(ni)
    for i,c in enumerate(cen):
        if c is None or size[i]<60*(N/1024)**2: continue
        f=F(int(np.clip(np.sqrt(size[i])*z/3.5,14,40))); d.text((c[0]*z,c[1]*z),str(i),fill=(255,255,255),font=f,anchor="mm",stroke_width=3,stroke_fill=(190,0,0)); b=F(int(np.clip(np.sqrt(size[i])*2048/N/2.6,16,110))); nd.text((c[0]*2048/N,c[1]*2048/N),str(i),fill=(0,0,0),font=b,anchor="mm",stroke_width=2,stroke_fill=(255,255,255))
    im.save(piece.OUT+f"_{key}{tag}_map.png"); ni.save(piece.OUT+f"_{key}{tag}_number.png",compress_level=1)
    a=t.rgb[t.real][::37]; q=np.concatenate([a/(a.sum(1,keepdims=True)+.02)*3,.15*np.log(a.sum(1,keepdims=True)+.05)],1); r=np.random.default_rng(1); k=q[r.choice(len(q),7,replace=False)]
    for _ in range(25): l=((q[:,None]-k)**2).sum(-1).argmin(1); k=np.array([q[l==j].mean(0) if (l==j).any() else k[j] for j in range(7)])
    print(f"== {key} {n} {t.name} ({N} px) tint {t.tint.tolist()}\n   colors:",", ".join(f"{(np.median(a[l==j],0)*255).round().astype(int).tolist()} {np.mean(l==j)*100:.0f}%" for j in np.argsort(-np.bincount(l,minlength=7)) if (l==j).any()))
    print("   panels:"," ".join(f"{i}:{max(p['cm']):.0f}x{p['width']:.1f}"+("M" if p.get("mirror") else "")+("w" if p["extra"] else "")+(f"x{p['copies']}" if p["copies"]>1 else "") for i,p in enumerate(t.P) if size[i]>=60*(N/1024)**2 and i<70))
if __name__=="__main__":
    key,*a=sys.argv[1:]; C=piece.config(key)
    for n in([int(x) for x in a] or piece.todo(C)): run(key,n)
