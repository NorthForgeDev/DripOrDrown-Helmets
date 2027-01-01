"""Any piece of gear with any number of color textures in other colors. Everything about one piece sits in pieces/<key>.py as C=dict(...).
piece.py <key> stencil [n ...]                -> <work>/textures/_<key>__<n>_stencil.png (green cloth, red webbing, violet padding, blue kept, yellow colored plastic) and _shading.png
piece.py <key> make <n,n,..|all> <color|all>  -> <work>/textures/<key>_<color>__<n>.png (twice the original, at most 2048; alpha of the original kept)
n = place of the texture in "color_textures" of the list (1, 2, ...). Method as for the backpacks (bags/bag.py): every sewn panel is cut from its own place in real cloth at real-life size; panels that go round an edge are cut from one piece."""
import sys,os,json,functools,importlib.util,numpy as np
sys.dont_write_bytecode=True; 
from PIL import Image,ImageDraw,ImageFilter
import geo,uses
Image.MAX_IMAGE_PIXELS=None
from paths import WORK as R,OUT,PIECES,PATTERNS; CLS=("fabric","web","pad","keep","hard"); LUM=np.array([.3,.59,.11],np.float32)
hexa=lambda c:np.array([int(c[i:i+2],16) for i in(0,2,4)],np.float32)/255
pic=lambda f:np.array(Image.open(PATTERNS+f))
# --- looks: exactly the ones of the finished backpacks. fabric, webbing, padding, g (below 1 lifts the dark folds)
SOLID=dict(black=("2b2b2c","272727","242425",1.),ranger_green=("4b4f41","464a3c","404437",.75),olive_drab=("42442c","3e4029","383a26",.75),coyote=("614f38","5a4933","51422e",.8),wolf_gray=("565755","51524f","4a4b49",.8))
CAMO=dict(woodland=("40442f","363929",1.),multicam_black=("252523","222221",.85),emr=("454c37","393f2f",.85),flora=("40472f","363b29",.85),multicam=("5a503a","4a4331",.85),atacs_fg=("4a4f3b","3e4232",.85))
HARD=dict(black="222223",multicam_black="212121",ranger_green="3d4135",olive_drab="353724",coyote="4b3d2b",wolf_gray="3f403f",woodland="373b28",emr="3b4230",flora="373d28",atacs_fg="3f4432",multicam="4c4331")
LABEL=dict(multicam="MultiCam",ranger_green="Ranger Green",olive_drab="Olive Drab",woodland="M81 Woodland",multicam_black="MultiCam Black",coyote="Coyote",wolf_gray="Wolf Gray",emr="EMR",atacs_fg="A-TACS FG",flora="Flora",black="Black")
@functools.lru_cache(None)
def sheet(name):
    """colors 0-255 as bytes, px per metre, seamless repeat or not"""
    u8=lambda x:np.clip(x+.5,0,255).astype(np.uint8)
    if name=="woodland": return np.array([[106,95,74],[57,67,48],[67,55,42],[33,31,28]],np.uint8)[pic("m81.png")],772*4,True
    if name=="emr": return np.array([[97,97,72],[62,71,49],[67,54,43],[35,37,33]],np.uint8)[pic("emr.png")],222,False
    if name=="flora": return np.array([[104,101,70],[54,68,48],[80,65,46]],np.uint8)[pic("flora.png")],1227*3,False
    if name=="multicam_black": return u8(np.clip((pic("multicam_black.png")[...,:3].astype(np.float32)+1.6-34)*1.45+37,6,255)),1300*3,False
    if name=="multicam": import multicam; return u8(multicam.fix(pic("multicam.png")[...,:3].astype(np.float32)*.9)),920*3,False
    if name=="atacs_fg": return u8(pic("atacs_fg.png")[...,:3].astype(np.float32)*.86),933*3,False
AVOID=dict(multicam=[(2488,680),(2857,985),(2510,1437)])                                                        # places in the sheet (px) with a square brown shape that looks like a join: kept out of the cuts where there is room
# --- blurs
def bl(x,r):
    n=int(np.ceil(2.6*r)); k=np.exp(-np.arange(-n,n+1)**2/(2*r*r)); k=(k/k.sum()).astype(np.float32); x=x.astype(np.float32)
    for ax in(0,1):
        p=np.pad(x,[(n,n) if a==ax else (0,0) for a in(0,1)],mode="edge"); o=np.zeros_like(x)
        for i,w in enumerate(k): o+=w*(p[i:i+x.shape[0]] if ax==0 else p[:,i:i+x.shape[1]])
        x=o
    return x
def wbl(x,w,r):
    """blur that only counts where w is set; coarse for big radii"""
    N=x.shape[0]
    if r>=5:
        s=2 if r<12 else 4 if r<30 else 8; f=lambda q:np.array(Image.fromarray(q.astype(np.float32)).resize((N//s,N//s),Image.BOX)); a,b=bl(f(x*w),r/s),bl(f(w),r/s); return np.array(Image.fromarray(a/np.maximum(b,1e-3)).resize((N,N),Image.BICUBIC))
    return bl(x*w,r)/np.maximum(bl(w.astype(np.float32),r),1e-3)
def smooth(m,n=9,b=.8):                             # crisp mask without crumbs
    im=Image.fromarray((m*255).astype("uint8"))
    for _ in range(2): im=im.filter(ImageFilter.MedianFilter(n))
    return np.array(im.filter(ImageFilter.GaussianBlur(b))).astype(np.float32)/255
# --- configs
def config(key):
    f=PIECES+f"{key}.py"; C={}
    if os.path.exists(f): sp=importlib.util.spec_from_file_location("cfg_"+key,f); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m); C=dict(m.C)
    P=uses.pieces()[key]; C["clone"]=P["clone"]; C.setdefault("colors",P["make"]); C.setdefault("angle",25); C["all"]=P["color_textures"]; C.setdefault("textures",{}); C.setdefault("untouched",[]); return C
def todo(C): return [n+1 for n,t in enumerate(C["all"]) if t not in C["untouched"]]
def draft(C,key,color,n): return f"{key}_{color}"+("" if len(C["all"])==1 else f"__{n}")+".png"
def panels(u,C,name):
    """All sewn panels that use this texture, biggest first, dropped model first, then what only the worn one has. Copies on the same place of the texture (several equal pouches) are one panel. Returns panels, V, T, F."""
    Vs=[];Ts=[];Fs=[];P=[]; nv=nt=nf=0; seen={}
    for k,m in enumerate(geo.models(u,C)):
        if m is None or name not in m[1]: continue
        V,T,F,G=geo.load(m[0],[i for i,t in enumerate(m[1]) if t==name]); V=V@(geo.turn(u["key"],u,C).T if k else np.eye(3))
        for isl in geo.islands(T,F):
            for f in geo.connected(V,F,isl):
                q=geo.measure(V,T,F,f); b=q["box"]; sh=np.floor((b[[0,1]]+b[[2,3]])/2); q["shift"]=sh; q["box"]=b-np.r_[sh,sh]; q["f"]=f+nf; q["extra"]=bool(k); t=tuple(np.round(q["box"]*300).astype(int))
                if q["B"]<1e-9: continue
                old=next((seen[z] for z in((t[0]+a,t[1]+c,t[2]+d,t[3]+e) for a in(0,-1,1) for c in(0,-1,1) for d in(0,-1,1) for e in(0,-1,1)) if z in seen),None)
                if old is not None: old["copies"]+=not k; continue
                if abs(q["sign"])<.9:                                            # both halves on one place of the texture: print would be mirrored where they meet
                    u_=T[F[f][:,:,1]]; d1,d2=u_[:,1]-u_[:,0],u_[:,2]-u_[:,0]; h=f[(d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0])<0]; q["mirror"]=True
                    if len(h): z=geo.measure(V,T,F,h); q.update(du=z["du"],dv=z["dv"])
                q["copies"]=1; seen[t]=q; P.append(q)
        Vs.append(V); Ts.append(T); Fs.append(F+np.array([nv,nt])); nv+=len(V); nt+=len(T); nf+=len(F)
    P.sort(key=lambda p:(p["extra"],-p["B"]*p["k"]**2))
    for p in P: w,h=(p["box"][2]-p["box"][0])*p["k"]*100,(p["box"][3]-p["box"][1])*p["k"]*100; p["cm"]=(w,h); p["width"]=min(2*p["B"]*p["k"]**2*5e3/max(w,h,1e-6),w,h)
    return P,np.concatenate(Vs),np.concatenate(Ts),np.concatenate(Fs)
class Tex:
    """one color texture of a piece"""
    def __init__(s,key,n,shade=True):
        s.key,s.n=key,n; s.C=C=config(key); s.name=C["all"][n-1]; s.u=geo.info(key); M=dict(C["textures"].get(s.name,{})); s.like=None
        if "like" in M: a=config(M["like"][0]); s.like=(M["like"][0],M["like"][1]); M={**a["textures"][s.like[1]],**M}                    # same pouch on another rig: its stencil
        s.M=M; s.mat=next(m for m in s.u["materials"].values() if (m["tex"].get("_MainTex") or [""])[0]==s.name); s.normal=(s.mat["tex"].get("_BumpMap") or [None])[0]; s.tint=np.array(M.get("tint",s.mat["colors"].get("_Color",[1,1,1,1])[:3]),np.float32)
        o=Image.open(R+f"source/pieces/{key}/{s.name.replace('/','_')}.png").convert("RGBA"); s.N=N=min(2048,2*o.width); fit=lambda q:q.resize((N,N),Image.LANCZOS) if q.width!=N else q; s.alpha=fit(o.getchannel("A")); s.rgb=np.array(fit(o.convert("RGB"))).astype(np.float32)/255
        s.P,s.V,s.T,s.F=panels(s.u,C,s.name); s.place(); s.stencil()
        if shade: s.shading()
    def place(s):
        """own: number of the panel of each texel (1, 2, ...); near: the closest texel inside a panel, so that everything goes on past the edges"""
        N=s.N; own=np.zeros((N,N),np.int32)
        def tri(p): u=s.T[s.F[p["f"]][:,:,1]].copy(); u[...,1]=1-u[...,1]; return (u-p["shift"])*N-.5
        im=Image.new("I",(N,N),0); d=ImageDraw.Draw(im)
        for n,p in enumerate(s.P):
            if not p["extra"]: [d.polygon([tuple(q) for q in t],fill=n+1,outline=n+1) for t in tri(p)]
        own=np.array(im)
        for n,p in enumerate(s.P):
            if p["extra"]:
                im=Image.new("L",(N,N)); d=ImageDraw.Draw(im); [d.polygon([tuple(q) for q in t],fill=1,outline=1) for t in tri(p)]; own=np.where((np.array(im)>0)&(own==0),n+1,own)
        s.real=own>0; Y,X=np.mgrid[:N,:N].astype(np.int32)
        for _ in range(14):
            for ax,v in((0,1),(0,-1),(1,1),(1,-1)): h=np.roll(own,v,ax); m=(h>0)&(own==0); own[m]=h[m]; Y[m]=np.roll(Y,v,ax)[m]; X[m]=np.roll(X,v,ax)[m]
        s.own,s.near=own,(Y,X)
    def at(s,x,y): return s.own[min(s.N-1,int(y*s.N/1024)),min(s.N-1,int(x*s.N/1024))]
    def draw(s,items,blur=.8):
        """items: box (x0,y0,x1,y1), polygon [(x,y),...], line (width,[(x,y),...]) or dot (radius,(x,y)); always as if the texture were 1024 px"""
        N=s.N; im=Image.new("L",(N,N)); d=ImageDraw.Draw(im); k=N/1024
        for p in items:
            if len(p)==2 and not hasattr(p[0],"__len__") and not hasattr(p[1][0],"__len__"): q,(x,y)=p; d.ellipse([(x-q)*k,(y-q)*k,(x+q)*k,(y+q)*k],fill=255); continue
            if len(p)==2 and not hasattr(p[0],"__len__"): d.line([(x*k,y*k) for x,y in p[1]],fill=255,width=max(1,int(p[0]*k+.5)),joint="curve"); continue
            if not hasattr(p[0],"__len__"): x0,y0,x1,y1=p; p=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
            d.polygon([(x*k,y*k) for x,y in p],fill=255)
        return np.array(im.filter(ImageFilter.GaussianBlur(blur))).astype(np.float32)/255
    def stencil(s):
        M=s.M; N=s.N; K=len(CLS); n=len(s.P); base=np.array([0]+[0 if p["width"]>=M.get("fabric_width",5) else 1 for p in s.P],np.uint8); sure=np.zeros(n+1,bool)           # wide panels are cloth, narrow ones webbing ...
        if M.get("base"): base[1:]=CLS.index(M["base"])                                                       # ... or all the same
        if M.get("by_panel"):                                                                                  # each whole panel to the class of the nearest color [(class,(r,g,b)),...]; cloth color on a narrow panel stays webbing
            c=np.array([q[1] for q in M["by_panel"]],np.float32); f=lambda q:np.concatenate([q/(q.sum(-1,keepdims=True)+4)*3,.15*np.log(q.sum(-1,keepdims=True)+12)],-1); cf=f(c); fl=s.own.ravel(); o=np.argsort(fl,kind="stable"); at=np.searchsorted(fl[o],np.arange(n+2)); px=s.rgb.reshape(-1,3)
            for i in range(1,n+1):
                if at[i+1]-at[i]>3: v=M["by_panel"][int(((f(np.median(px[o[at[i]:at[i+1]]],0)*255)-cf)**2).sum(-1).argmin())][0]; base[i]=base[i] if v=="fabric" else CLS.index(v)
        ids=dict(M.get("ids",{}))
        if s.like and ids and "ids" not in s.C["textures"][s.name]:                                           # numbers of the other rig: the panel here that covers the same place (it may be cropped)
            Q=panels(geo.info(s.like[0]),config(s.like[0]),s.like[1])[0]; B=np.array([p["box"] for p in s.P]); area=lambda b:np.maximum(b[...,2]-b[...,0],0)*np.maximum(b[...,3]-b[...,1],0); new={}; lost=[]
            for c,v in ids.items():
                for i in v:
                    b=Q[i]["box"]; x=area(np.concatenate([np.maximum(B[:,:2],b[:2]),np.minimum(B[:,2:],b[2:])],1)); o=x/(area(B)+area(b)-x+1e-12); k=int(o.argmax()); new.setdefault(c,[]).append(k) if o[k]>.5 else lost.append(i)
            ids=new
            if lost: print("like: no such panel here (normal when this rig does not show that part):",lost)
        plain=list(ids.pop("plain",())); ids["pad"]=list(ids.get("pad",()))+plain                             # "plain": cloth whose halves share one place (a print would be mirrored): lining color on camos, like all other cloth on solid colors
        for c in CLS:
            for i in ids.get(c,()):                                                                           # single panels by number (parts.py)
                if i<n: base[i+1]=CLS.index(c); sure[i+1]=True
            for x,y in M.get("panels",{}).get(c,()): i=s.at(x,y); base[i]=CLS.index(c); sure[i]=i>0           # ... or by a point inside
        m=np.eye(K,dtype=np.float32)[base[s.own]]; s.sure=sure
        if "by_color" in M:                                                                                   # parts of different color in the original: every spot goes to the nearest color [(class,(r,g,b)),...]
            c=np.array([q[1] for q in M["by_color"]],np.float32)/255; w=M.get("by_color_light",.15); a=np.stack([bl(s.rgb[...,i],M.get("by_color_blur",1.5)) for i in range(3)],-1); f=lambda q:np.concatenate([q/(q.sum(-1,keepdims=True)+.02)*3,w*np.log(q.sum(-1,keepdims=True)+.05)],-1); q,c=f(a),f(c); lab=np.stack([((q-k)**2).sum(-1) for k in c],-1).argmin(-1)
            cl=np.array([CLS.index(x[0]) for x in M["by_color"]])[lab]; cl=np.where((cl==0)&(base[s.own]==1),1,cl) if M.get("narrow_web",True) else cl                      # cloth color on a narrow panel: webbing
            w=np.stack([smooth(cl==i,M.get("by_color_median",9)) for i in range(K)],-1); w/=np.maximum(w.sum(-1,keepdims=True),.01); on=((~sure)[s.own]&(s.own>0))[...,None].astype(np.float32)
            if M.get("by_color_in"): on=on*s.draw(M["by_color_in"])[...,None]
            m=m*(1-on)+w*on
        for q in M.get("draw",()):                                                                            # painted over that, in this order; "keep!": only whole small panels (mostly) under the shapes
            c,items=q[0],q[1]
            if c.endswith("!"): w=s.draw(items); z=np.bincount(s.own.ravel(),minlength=n+1); t=np.bincount(s.own.ravel(),weights=w.ravel(),minlength=n+1)/np.maximum(z,1); t[0]=0; w=(t>.6)[s.own].astype(np.float32)[...,None]
            else: w=s.draw(items)[...,None]
            if len(q)>2: w=w*np.isin(s.own,[i+1 for i in q[2]])[...,None]                                      # third entry: only on these panels
            m*=1-w; m[...,CLS.index(c.rstrip("!"))]+=w[...,0]
        if "dark_keep" in M:                                                                                  # black plastic on colored cloth: (limit of brightness, limit of color) in the boxes "dark_in"
            l,c=M["dark_keep"]; a=np.stack([bl(s.rgb[...,i],.9) for i in range(3)],-1); w=smooth((a@LUM<l)&(np.ptp(a,-1)<c*a.sum(-1)),5)*s.draw(M["dark_in"]); m*=1-w[...,None]; m[...,3]+=w
        if "hard_neutral" in M:                                                                               # colored plastic with scraps of cloth or an old print round it is given as boxes: only neutral or dark spots stay "keep"
            q=M["hard_neutral"]; a=np.stack([bl(s.rgb[...,i],1.2) for i in range(3)],-1); t=np.clip(((a[...,1]-a[...,2])/(a.sum(-1)+.02)-q.get("at",.022))/.02,0,1); t=np.where(a.sum(-1)<.12,t*.6,t)*(s.draw(q["in"]) if q.get("in") else 1); w=m[...,3]*t; m[...,3]-=w; m[...,CLS.index(q.get("to","web"))]+=w
        s.m=m[s.near]; s.rgbn=s.rgb[s.near]; s.plain=np.isin(s.own,[i+1 for i in plain])
        if M.get("gray"): q=M["gray"]; w=np.maximum(s.draw(q.get("at",())),np.isin(s.own,[i+1 for i in q.get("ids",())])*1.)[...,None]; s.rgbn=s.rgbn*(1-w)+w*(s.rgbn@LUM)[...,None]*q.get("light",.8)          # kept parts with a rim or stain of the old cloth color: only their light and shadow
    def relief(s,k):
        """small folds and stitching from the normal map (light from the top left of the texture)"""
        if not k or not s.normal: return 1.
        n=np.array(Image.open(R+f"source/pieces/{s.key}/{s.normal}.png").convert("RGBA").resize((s.N,s.N),Image.LANCZOS)).astype(np.float32)/127.5-1; x,y=n[...,3],n[...,1]; z=np.sqrt(np.clip(1-x*x-y*y,0,1)); return np.clip(1+k*((-.35*x+.6*y)+(z-1)*1.2),.45,1.5)
    def uncamo(s,w):
        """brightness of printed cloth without the print, as on the backpacks: soft=<radius> for soft prints, edges=True for big shapes, else small crisp ones (EMR)"""
        O=s.M["old_camo"]
        if O.get("soft"): import soft; s.lab=np.zeros((s.N,s.N),int); return soft.light(s,w,bl,wbl)
        if O.get("edges"): import uncamo; return uncamo.by_edges(s,w,bl,wbl)
        K=np.array(O["colors"],np.float32)/255; a=s.rgb; lum=a@LUM; k=K@LUM; ok=w>.5; I=wbl(lum,w,14)/k.mean()
        for n in range(7):
            f=a/np.maximum(I,.05)[...,None]; ch=f/np.maximum(f.sum(-1),.02)[...,None]; D=np.stack([((ch-c/c.sum())**2).sum(-1)*O.get("hue",260)+((f@LUM-l)**2)*O.get("light",18) for c,l in zip(K,k)],-1); lab=D.argmin(-1)
            smp=ok&(lum>.06); K=np.array([np.median(f[smp&(lab==i)][::7],0) if (smp&(lab==i)).sum()>999 else K[i] for i in range(len(K))]); k=K@LUM; I=wbl(lum/k[lab],w*(lum>.01),(14,10,8,7,6,6,6)[n])
        print("old colors",(K*255).round().tolist(),"share",(np.bincount(lab[ok],minlength=len(K))/max(ok.sum(),1)).round(2).tolist()); s.lab=lab
        e=np.exp(-D/.02); e/=np.maximum(e.sum(-1),1e-9)[...,None]; e=np.stack([bl(e[...,i],.7) for i in range(len(K))],-1)@k; fine=np.clip(lum/np.maximum(e*I,.01),.4,1.6); fine=np.array(Image.fromarray((fine*150).astype("uint8")).filter(ImageFilter.MedianFilter(3))).astype(np.float32)/150; lo=np.maximum(wbl(I,w,60),1e-4); return lo*np.clip(I/lo,.2,2.5)**O.get("mid",.6)*fine**O.get("fine",.35)*s.relief(O.get("relief",.8))               # mid: stains between the size of a print shape and of the panel are weakened, folds come from the normal map
    SPREAD=dict(fabric=.30,web=.42,pad=.42)                                                                     # how dark the darkest tenth of the finished backpacks is against their middle (natural log, before g)
    def shading(s):
        """Folds, stitching and dirt of the original without its color. The middle of each class is brought to the same value on every texture (.95, like the backpacks), so a pouch matches its carrier whatever color it had."""
        lum=s.rgb@LUM; s.sh=[]; Q=s.M.get("shade",{}); O=s.M.get("old_camo"); cols=O.get("on",("fabric","pad")+(("web",) if O.get("web") else ())) if O else ()
        clean=None
        if O:
            only=np.isin(s.own,[i+1 for i in O["only"]]) if "only" in O else s.own>0; only&=~np.isin(s.own,[i+1 for i in O.get("but",())]); w=sum(s.m[...,CLS.index(c)] for c in cols)*s.real*only; clean=s.uncamo(w); z=w>.9; clean=np.where(only,clean/max(np.median(clean[z]),1e-4),lum/max(np.median(lum[(w<.1)&(s.m[...,0]>.9)&s.real]) if (w<.1).any() and ((w<.1)&(s.m[...,0]>.9)&s.real).any() else 1,1e-4))       # printed panels without their print, the others as they are, both to the same middle
        for i,c in enumerate(CLS[:3]):
            q=dict(g=.95,even=.4,r=45.); q.update(Q.get(c,{})); w=s.m[...,i]; ok=(w>.9)&s.real
            if ok.sum()<50: ok=(w>.3)&s.real
            if ok.sum()<20: s.sh.append(np.ones_like(lum)*.95); continue
            L=clean if c in cols else lum
            if s.M.get("groups"):                                                                              # parts of one class with different old colors ("by_color" with the same class twice, or boxes): each to the same middle
                for g in s.M["groups"]: f=s.draw(g); z=(f>.9)&ok; L=L*(1-f)+f*L*np.median(L[ok])/max(np.median(L[z]),.01) if z.sum()>50 else L
            if q.get("level",.75): L=s.level(L,ok,q.get("level",.75))
            L=L/np.median(L[ok]); lo=wbl(L,(w>.5)*s.real*1.,q["r"]); L=L/np.clip(lo,.12,3)**q["even"]; L=L/np.median(L[ok])
            a=np.log(np.maximum(np.percentile(L[ok][::3],10),.02)); g=min(1.,max(.35,-s.SPREAD[c]*1.25/a)) if a<-s.SPREAD[c]*1.25 else 1.                                      # pouches with very deep baked shadows are calmed down
            L=np.clip(L,0,q.get("top",1.7))**(g*q["g"])*.95; s.sh.append(L[s.near])
        k=s.m[...,4]; ok=(k>.9)&s.real
        if ok.sum()>50:                                                                                       # colored plastic: its light and shadow without its color
            f=ok&(lum>np.percentile(lum[ok],45)); l=lum/np.median(lum[f]); lo=wbl(l,ok*1.,30.); l=l/np.clip(lo,.35,1.6)**s.M.get("hard_even",.45); l=np.where(l>1.05,1.05+(l-1.05)*.45,l); s.hl=np.clip(l,0,1.5)[s.near]
        else: s.hl=np.ones_like(lum)
    def level(s,L,ok,k):
        """Panels of one class that had different old colors or very different baked light (tan and green pouches on one rig): every panel is brought most of the way to the same middle."""
        own=s.own; n=len(s.P)+1; c=np.bincount(own[ok],minlength=n); mid=np.median(L[ok]); g=np.ones(n,np.float32)
        for i in np.nonzero(c>40)[0]: g[i]=np.clip(mid/max(np.median(L[(own==i)&ok]),.004),.3,4)**k
        return L*g[own]
    def cuts(s,PXM,size,tile,seed,low):
        """Where each panel lies in the cloth: 2x3 matrices. Up in the print is up on the wearer. Panels that hang together round a soft edge go on in the print."""
        W,H=size; r=np.random.default_rng(seed); A=np.zeros((len(s.P)+1,6),np.float32); s.warp={}; fix={s.at(x,y):v for (x,y),v in s.M.get("cuts",{}).items()}; L=[]
        _,at=np.unique(np.round(s.V,4),axis=0,return_inverse=True); at=at.ravel()
        for n,p in enumerate(s.P):
            down=np.array([-p["du"][2],-p["dv"][2]])
            if np.hypot(*down)<.4: b=np.array(s.C.get("toward_front",(0,1,0)),float); down=np.array([p["du"]@b,p["dv"]@b])           # lying flat: up is towards the wearer
            a=np.arctan2(down[1],down[0])-np.pi/2; q=np.round(a/(np.pi/2))*np.pi/2; a=q if abs(a-q)<np.radians(9) else a; c,z=np.cos(a),np.sin(a); M=np.array([[c,z],[-z,c]])*p["k"]*PXM; M=M*[[-1],[1]] if s.turned(p) else M; b=p["box"]; co=np.array([M@v for v in((b[0],b[1]),(b[2],b[1]),(b[0],b[3]),(b[2],b[3]))]); v={}
            if 1 or s.m is not None:
                f=s.F[p["f"]]; e=s.V[f[:,:,0]]; nr=np.cross(e[:,1]-e[:,0],e[:,2]-e[:,0]); nr/=np.linalg.norm(nr,axis=1,keepdims=True)+1e-12
                for t,q in zip(f,nr):
                    for x in t: uv=s.T[x[1]]; v.setdefault(at[x[0]],[np.array([uv[0]-p["shift"][0],1-uv[1]-p["shift"][1]]),np.zeros(3)])[1]+=q
            L.append((M,co.min(0),co.max(0),v))
        cloth=[n for n in range(len(s.P)) if (s.m[...,0][s.own==s.P[n].get("of",n)+1]>.5).any()]; put={}
        for n in cloth:
            M,lo,hi,v=L[n]; o=None
            k=s.P[n].get("of")
            if k in put:                                                                                       # second half of a mirrored panel: turned so that the edge both share fits the first half
                w=L[k][3]; c=[x for x in v if x in w]
                if len(c)>1:
                    X=np.array([v[x][0]*[-1,1] for x in c])*s.P[n]["k"]*PXM; Y=np.array([L[k][0]@w[x][0] for x in c]); U,_,Z=np.linalg.svd((X-X.mean(0)).T@(Y-Y.mean(0))); D=np.diag([1,np.sign(np.linalg.det(Z.T@U.T))]); Rr=Z.T@D@U.T
                    Mn=Rr@np.diag([-1.,1.])*s.P[n]["k"]*PXM; cs=(Mn*M).sum()/2/(s.P[n]["k"]*PXM)**2; gap=np.sqrt((((X-X.mean(0))@Rr.T-(Y-Y.mean(0)))**2).sum(1).mean())/PXM
                    if gap<.02: M=Mn; b=s.P[n]["box"]; co=np.array([M@q for q in((b[0],b[1]),(b[2],b[1]),(b[0],b[3]),(b[2],b[3]))]); lo,hi=co.min(0),co.max(0); L[n]=(M,lo,hi,v)
                    else: print("halves do not line up:",k,n,np.degrees(np.arccos(np.clip(cs,-1,1))).round(),"gap cm",round(float(gap*100),1))
            soft=s.M.get("soft")
            if soft and n+1 not in fix:                                                                        # curved shells: turned to fit the neighbor, the rest of the gap is made up for by bending the print near the seam
                best=None
                for k in put:
                    c=s.shared(v,L[k][3])
                    if len(c)<3: continue
                    X=np.array([M@v[x][0] for x in c]); Y=np.array([s.goes(L[k][0],put[k],k,L[k][3][x][0]) for x in c]); ln=np.ptp(X,0).max()/PXM
                    if ln<.03: continue
                    U,_,Z=np.linalg.svd((X-X.mean(0)).T@(Y-Y.mean(0))); D=np.diag([1,np.sign(np.linalg.det(Z.T@U.T))]); Rr=Z.T@D@U.T; gap=np.sqrt((((X-X.mean(0))@Rr.T-(Y-Y.mean(0)))**2).sum(1).mean())/PXM
                    if s.M["soft"]=="say": print(s.key,"panel",n,"to",k,"corners",len(c),"seam cm",round(ln*100),"gap cm",round(gap*100,1))
                    if gap<.05 and (best is None or ln>best[0]): best=(ln,Rr,Y.mean(0)-Rr@X.mean(0))
                if best:
                    M=best[1]@M; o=best[2]; b=s.P[n]["box"]; co=np.array([M@q for q in((b[0],b[1]),(b[2],b[1]),(b[0],b[3]),(b[2],b[3]))]); lo,hi=co.min(0),co.max(0); L[n]=(M,lo,hi,v)
            if n+1 in fix: o=np.array(fix[n+1])*PXM/100-lo
            elif o is not None: pass
            elif not s.M.get("loose"):
                best=[]
                for k,ok_ in put.items():
                    w=L[k][3]; c=[x for x in v if x in w and v[x][1]@w[x][1]>.25*np.linalg.norm(v[x][1])*np.linalg.norm(w[x][1])]
                    if len(c)<2: continue
                    d=np.array([L[k][0]@w[x][0]+ok_-M@v[x][0] for x in c]); q=d.mean(0); e=np.sqrt(((d-q)**2).sum(1).mean())/PXM
                    if e<(.04 if s.P[n].get("of")==k else .02): best.append((-len(c)-999*(s.P[n].get("of")==k),q))         # the other half of a mirrored panel comes first: no join down the middle
                if best: q=min(best,key=lambda b:b[0])[1]; o=q if tile or((lo+q>=0).all() and (hi+q<=[W,H]).all()) else None
            if o is None and s.P[n]["copies"]>1 and s.P[n]["width"]>2.5: o=s.calm(M,s.P[n]["box"],lo,hi,(W,H),tile,r,low,PXM)
            if o is None:
                fr=np.array([W,H])-(hi-lo); few=None
                for _ in range(200):
                    q=(np.where(tile,r.random(2)*[W,H],np.where(fr>0,r.random(2)*np.maximum(fr,0),0)))-lo; h=s.hits(q,lo,hi)
                    if few is None or h<few: few,o=h,q
                    if not few: break
            if s.M.get("soft"):
                pt=[(v[x][0],s.goes(L[k][0],put[k],k,L[k][3][x][0])-M@v[x][0]-o) for k in put for x in s.shared(v,L[k][3])]
                pt=[q for q in pt if np.linalg.norm(q[1])<.07*PXM]
                if pt: d=np.array([q[1] for q in pt]); s.warp[n+1]=(np.array([q[0] for q in pt]),d,max(.05,2.2*np.linalg.norm(d,axis=1).max()/PXM)/s.P[n]["k"])
            put[n]=o; A[n+1]=[M[0,0],M[0,1],o[0],M[1,0],M[1,1],o[1]]
        return A
    def shared(s,v,w): return [x for x in v if x in w and v[x][1]@w[x][1]>.25*np.linalg.norm(v[x][1])*np.linalg.norm(w[x][1])]
    def bend(s,n,uv):
        """how far the print of panel n is pushed at these places of the texture: exact on the seam, nothing further in"""
        if n not in s.warp: return np.zeros_like(uv)
        X,d,far=s.warp[n]; r=((uv[:,None]-X[None])**2).sum(2); w=1/(r+1e-9); return (w@d)/w.sum(1,keepdims=True)*np.exp(-r.min(1)/far**2)[:,None]
    def goes(s,M,o,n,uv): return M@uv+o+s.bend(n+1,uv[None])[0]
    def turned(s,p):
        """lies face down on the texture: its print has to be turned over, or two panels that meet show a mirror image"""
        if "flip" in p: return p["flip"]
        u=s.T[s.F[p["f"]][:,:,1]]; a,b=u[:,1]-u[:,0],u[:,2]-u[:,0]; d=a[:,0]*b[:,1]-a[:,1]*b[:,0]; return bool(d.sum()>.9*np.abs(d).sum())
    def hits(s,o,lo,hi): return sum(bool((lo+o-60<p).all() and (hi+o+60>p).all()) for p in s.avoid)
    def calm(s,M,b,lo,hi,size,tile,r,low,PXM,tries=250):
        """Several equal pouches side by side show the same print: takes a piece of cloth without one shape that catches the eye."""
        W,H=size; w,h=(b[2]-b[0]),(b[3]-b[1]); k=np.linalg.norm(M[0])/PXM*100; nx,ny=max(4,int(w*k*2)),max(4,int(h*k*2))                       # one sample per half centimetre
        uv=np.stack(np.meshgrid(b[0]+(np.arange(nx)+.5)/nx*w,b[1]+(np.arange(ny)+.5)/ny*h),-1)@M.T; mean=low.reshape(-1,3).mean(0); fr=np.array([W,H])-(hi-lo); fx,fy=low.shape[1]/W,low.shape[0]/H
        O=r.random((tries,2))*([W,H] if tile else np.maximum(fr,0))-lo; X=(uv[None]+O[:,None,None]); a=low[(X[...,1]*fy).astype(int)%low.shape[0],(X[...,0]*fx).astype(int)%low.shape[1]]; e=np.linalg.norm(a-mean,axis=-1)      # all tries at once
        k=np.exp(-np.arange(-3,4)**2/2); k/=k.sum(); q=np.pad(e,((0,0),(3,3),(3,3)),mode="edge"); q=sum(w*q[:,n:n+e.shape[1]] for n,w in enumerate(k)); e=sum(w*q[:,:,n:n+e.shape[2]] for n,w in enumerate(k)).reshape(tries,-1)
        c=np.percentile(e,97,axis=1)+.6*e.std(1)+.5*np.linalg.norm(a.reshape(tries,-1,3).mean(1)-mean,axis=1)+40*np.array([s.hits(o,lo,hi) for o in O]); return O[c.argmin()]
    def cloth(s,name):
        PAT,PXM,tile=sheet(name); H,W=PAT.shape[:2]; N=s.N; s.avoid=np.array(AVOID.get(name,[]),float); A=s.cuts(PXM,(W,H),tile,sum(map(ord,s.key+s.name+name))+s.M.get("seed",0),np.array(Image.fromarray(PAT).resize((int(W/max(1,PXM/200)),int(H/max(1,PXM/200))),Image.BOX)).astype(np.float32)); out=np.zeros((N,N,3),np.float32); y,x=np.nonzero(s.m[...,0]>0); B=A[s.own[y,x]]; acc=np.zeros((len(y),3),np.float32); z=N/2048; B=B.copy()
        for n in s.warp:
            i=np.nonzero(s.own[y,x]==n)[0]
            if not len(i): continue
            q=np.stack([(x[i]+.5)/N,(y[i]+.5)/N],1); c=np.round(q*192).astype(int); u,k=np.unique(c[:,0]*1000+c[:,1],return_inverse=True); G=np.zeros((194,194,2)); gx,gy=np.meshgrid(np.arange(194),np.arange(194),indexing="ij"); near=np.zeros((194,194),bool); near[c[:,0],c[:,1]]=True; near[:-1]|=near[1:]; near[:,:-1]|=near[:,1:]; near[1:]|=near[:-1]; near[:,1:]|=near[:,:-1]; gi=np.nonzero(near); G[gi]=s.bend(n,np.stack(gi,1)/192.)
            f=q*192; j=np.minimum(f.astype(int),192); t=f-j; e=G[j[:,0],j[:,1]]*((1-t[:,0])*(1-t[:,1]))[:,None]+G[j[:,0]+1,j[:,1]]*(t[:,0]*(1-t[:,1]))[:,None]+G[j[:,0],j[:,1]+1]*((1-t[:,0])*t[:,1])[:,None]+G[j[:,0]+1,j[:,1]+1]*(t[:,0]*t[:,1])[:,None]; B[i,2]+=e[:,0]; B[i,5]+=e[:,1]
        fold=(lambda q,n:q%n) if tile else (lambda q,n:np.where((q//n)%2,n-1-q%n,q%n))
        for ox in(-.33,0,.33):
            for oy in(-.33,0,.33): u,v=(x+.5+ox)/N,(y+.5+oy)/N; acc+=PAT[fold(np.floor(B[:,3]*u+B[:,4]*v+B[:,5]).astype(int),H),fold(np.floor(B[:,0]*u+B[:,1]*v+B[:,2]).astype(int),W)]
        out[y,x]=acc/9/255; return out
    def make(s,name):
        if name in SOLID: f,w,p,g=SOLID[name]; f=hexa(f)
        else: w,p,g=CAMO[name]; f=s.cloth(name)
        w=s.M.get("web_to",{}).get(name,w); p=s.M.get("pad_to",{}).get(name,p)                              # straps and frame with a color of their own for a look (bag frame: black or olive drab)
        m=s.m; o=(m[...,0]*s.sh[0]**g)[...,None]*f+(m[...,1]*s.sh[1]**g)[...,None]*hexa(w)+(m[...,2]*s.sh[2]**g)[...,None]*(np.where(s.plain[...,None],f,hexa(p)) if name in SOLID else hexa(p))+(m[...,4]*s.hl**.85)[...,None]*hexa(s.M.get("hard_to",{}).get(name,HARD[name]))
        o=o/s.tint+m[...,3:4]*s.rgbn                                                                          # the game's material multiplies with this color: made up for, except on kept parts
        im=Image.fromarray((np.clip(o,0,1)*255+.5).astype("uint8")).convert("RGB"); im.putalpha(s.alpha); im.save(OUT+draft(s.C,s.key,name,s.n)); return [(np.median(o[(m[...,i]>.9)&s.real],0)*255).round().astype(int).tolist() if ((m[...,i]>.9)&s.real).sum()>200 else None for i in range(3)]
    def show(s):
        t="" if len(s.C["all"])==1 else f"__{s.n}"; c=np.array([[60,190,70],[220,60,50],[170,90,220],[60,110,240],[240,200,40]],np.float32); l=s.rgbn.mean(-1); o=(s.m@c)*(.25+.9*np.clip(l/max(np.percentile(l[s.real],85),.01),0,1))[...,None]*(.45+.55*s.real[...,None]); Image.fromarray(np.clip(o,0,255).astype("uint8")).save(OUT+f"_{s.key}{t}_stencil.png")
        if hasattr(s,"sh"): Image.fromarray(np.clip(sum(s.sh[i]*s.m[...,i] for i in range(3))*125+s.m[...,4]*s.hl*60,0,255).astype("uint8")).save(OUT+f"_{s.key}{t}_shading.png")
def extras(key):
    """original textures (brought to the output size) and normal maps the way Blender wants them"""
    C=config(key); u=geo.info(key)
    for n,t in enumerate(C["all"],1):
        q="" if len(C["all"])==1 else f"__{n}"; o=Image.open(R+f"source/pieces/{key}/{t.replace('/','_')}.png").convert("RGBA"); N=min(2048,2*o.width); o.resize((N,N),Image.LANCZOS).save(OUT+f"_{key}{q}_original.png",compress_level=1); m=next(m for m in u["materials"].values() if (m["tex"].get("_MainTex") or [""])[0]==t); b=(m["tex"].get("_BumpMap") or [None])[0]
        if b: x=np.array(Image.open(R+f"source/pieces/{key}/{b}.png").convert("RGBA")).astype(np.float32)/127.5-1; a,g=x[...,3],x[...,1]; Image.fromarray(((np.stack([a,g,np.sqrt(np.clip(1-a*a-g*g,0,1))],-1)*.5+.5)*255).astype("uint8")).save(OUT+f"_{key}{q}_normal.png",compress_level=1)
        else: Image.new("RGB",(64,64),(128,128,255)).save(OUT+f"_{key}{q}_normal.png")
if __name__=="__main__":
    key,what,*a=sys.argv[1:]; C=config(key); os.makedirs(OUT,exist_ok=True)
    ns=todo(C) if not a or a[0]=="all" else [int(x) for x in a[0].split(",")]
    for n in ns:
        t=Tex(key,n)
        if what=="stencil": t.show(); print(key,n,t.name,len(t.P),"panels; mirrored halves:",[i for i,p in enumerate(t.P) if p.get("mirror") and p["width"]>4])
        else:
            for c in(C["colors"] if len(a)<2 or a[1]=="all" else a[1].split(",")): print(key,n,c,t.make(c))
