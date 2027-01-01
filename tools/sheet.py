"""Contact sheet through tools/render.sh: any number of textures on one model, front and back.
sheet.py <key> <out name> <original|stencil|grid|number|color> ...  -> <work>/textures/<key>_<out name>.png
Out name starting with "worn": the worn model. All textures of the piece are laid side by side in one picture (the renderer knows only one per model); textures without a new version show the game's own. The tint of the material is put on, so it looks like the game.
At most two renders at a time on this machine (lock files in drafts/gear, shared by all sessions)."""
import sys,os,subprocess,msvcrt,time,numpy as np
sys.dont_write_bytecode=True; 
from PIL import Image
import geo,piece,paths
O=piece.OUT; key,out,*what=sys.argv[1:]; C=piece.config(key); u=geo.info(key); worn=out.startswith("worn"); obj,tex=geo.models(u,C)[worn]; n=len(C["all"]); tag=lambda i:"" if n==1 else f"__{i}"; tmp=O+f"_{key}_{out}_"
size=[Image.open(O+f"_{key}{tag(i)}_original.png").width for i in range(1,n+1)]; big=max(size); cell=[max(s,big//4) for s in size]; order=sorted(range(n),key=lambda i:-cell[i])
cols=max(1,int(np.ceil(np.sqrt(sum(c*c for c in cell))/big))); W=cols*big; spot={}; free=[(x*big,y*big,big) for y in range(-(-n//cols)) for x in range(cols)]      # big squares, cut into quarters for the small textures
for i in order:
    k=next(k for k,f in enumerate(free) if f[2]>=cell[i]); x,y,s=free.pop(k)
    while s>cell[i]: s//=2; free[k:k]=[(x+s,y,s),(x,y+s,s),(x+s,y+s,s)]
    spot[i]=(x,y,s)
H=max(y+s for x,y,s in spot.values()); shrink=.5 if max(W,H)>6200 else 1
def file(c,i):
    f=O+(f"_{key}{tag(i)}_{c}.png" if c in("original","stencil","grid","normal","number") else piece.draft(C,key,c,i)); return f if os.path.exists(f) else O+f"_{key}{tag(i)}_original.png"
def atlas(c):
    im=Image.new("RGB",(int(W*shrink),int(H*shrink)))
    for i,(x,y,s) in spot.items():
        q=Image.open(file(c,i+1)).convert("RGB").resize((int(s*shrink),)*2,Image.LANCZOS)
        if c!="normal": m=next(m for m in u["materials"].values() if (m["tex"].get("_MainTex") or [""])[0]==C["all"][i]); t=m["colors"].get("_Color",[1,1,1])[:3]; q=q if t==[1,1,1] else Image.merge("RGB",[b.point(lambda v,k=k:int(v*k+.5)) for b,k in zip(q.split(),t)])
        im.paste(q,(int(x*shrink),int(y*shrink)))
    p=tmp+c+".png"; im.save(p,compress_level=1); return p
Z=geo.normals(obj); L=["g x"]; o=[0,0]; M=geo.turn(key,u,C) if worn else np.eye(3)
for g,t in enumerate(tex):
    if t not in C["all"]: print("not in the list, left out of the picture:",t); continue
    V,T,F,_=geo.load(obj,[g]); V=V@M.T; x,y,s=spot[C["all"].index(t)]; nt=0; A=[]; B=[]
    for isl in geo.islands(T,F):
        uv=T[F[isl][:,:,1]].reshape(-1,2); sh=np.floor((uv.min(0)+uv.max(0))/2); uv=np.clip(uv-sh,.0005,.9995); B.append(np.stack([(x+uv[:,0]*s)/W,1-(y+(1-uv[:,1])*s)/H],1)); A.append(np.stack([F[isl][:,:,0].ravel(),np.arange(nt,nt+len(uv))],1)); nt+=len(uv)
    A=np.concatenate(A).reshape(-1,3,2); B=np.concatenate(B); VN=Z@M.T if len(Z)==len(V) else None; L+=["v %.6f %.6f %.6f"%tuple(v) for v in V]+(["vn %.4f %.4f %.4f"%tuple(v) for v in VN] if VN is not None else [])+["vt %.6f %.6f"%tuple(b) for b in B]+["f "+" ".join(f"{a+1+o[0]}/{b+1+o[1]}"+(f"/{a+1+o[0]}" if VN is not None else "") for a,b in f) for f in A]; o[0]+=len(V); o[1]+=len(B)
ob=tmp+"model.obj"; open(ob,"w",newline="\n").write("\n".join(L)+"\n"); nr=atlas("normal"); at=[atlas(c) for c in what]
slot=None
while slot is None:
    for i in(1,2):
        h=open(O+f"_render{i}.lock","a+"); h.seek(0)
        try: msvcrt.locking(h.fileno(),msvcrt.LK_NBLCK,1); slot=h; break
        except OSError: h.close()
    else: time.sleep(2)
r=paths.render(*[ob,nr,O+f"{key}_{out}.png",str(C["angle"])]+at); slot.close(); print(r.stdout[-300:],r.stderr[-300:])
for f in at+[nr,ob]: os.remove(f)
