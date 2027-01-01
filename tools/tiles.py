"""No repeated print on pouches that sit next to each other. The game lays equal pouches on one place of the texture, so they all get the same piece of print.
Here every copy gets a texture tile of its own: the texture becomes a grid of 2 or 4 tiles, the copies are spread over them (UV of the model), normal and gloss map are laid out as the same tiles.
Also: panels whose left and right half share one place (the print would be mirrored down the middle) get a tile for each half.
Only for camo looks; single colors keep the game's model.
tiles.py <key> plan                      what gets how many tiles
tiles.py <key> paint <n|all> <look|all>  <work>/textures/<key>_<look>__<n>_tiles.png   (also: <key>/plan.json for the builder)
tiles.py <key> view <name> <looks...>    sheet, dropped model with its tiles"""
import sys,os,json,subprocess,numpy as np
sys.dont_write_bytecode=True; 
from PIL import Image
import geo,piece,paths,uses
CAMOS=("multicam","multicam_black","woodland","emr","flora","atacs_fg"); R=piece.R; PLAN=R+"source/tiles/"
_config=piece.config
def config(key):
    """for camo looks "plain" cloth (mirrored halves) is printed like the rest, because its halves get their own tiles; "lining" in an entry: panels that stay plain"""
    C=_config(key); T={}
    for t,x in C["textures"].items():
        x=dict(x); i={c:list(v) for c,v in x.get("ids",{}).items()}; p=[n for n in i.pop("plain",[]) if n not in x.get("lining",())]
        if p: i["fabric"]=i.get("fabric",[])+p; i["pad"]=i.get("pad",[])+[n for n in x.get("lining",())]
        if i or "ids" in x: x["ids"]=i
        T[t]=x
    C["textures"]=T; return C
piece.config=config
SPLIT=.0040                             # m2 of printed cloth from which mirrored halves are separated
NEAR,GAP,SEEN,CLOTH=.30,.15,.15,.0012          # copies closer than this (m), looking the same way, with this much printed cloth (m2) must differ
def parts(V,T,F):
    """every sewn panel, each copy by itself: uv box without whole numbers, whole numbers, middle, direction, area, corners"""
    o=[]
    for isl in geo.islands(T,F):
        for f in geo.connected(V,F,isl):
            q=geo.measure(V,T,F,f)
            b=q["box"]; sh=np.floor((b[[0,1]]+b[[2,3]])/2); v=V[F[f][:,:,0]]; n=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]); a=np.linalg.norm(n,axis=1); A=a.sum()
            o.append(dict(f=f,box=b-np.r_[sh,sh],shift=sh,area=A/2,mid=(v.mean(1)*a[:,None]).sum(0)/max(A,1e-12),dir=n.sum(0)/max(A,1e-12)))
    return o
def turn(T,F,p): u=T[F[p["f"]][:,:,1]]; a,b=u[:,1]-u[:,0],u[:,2]-u[:,0]; d=a[:,0]*b[:,1]-a[:,1]*b[:,0]; return d.sum()/max(np.abs(d).sum(),1e-12)
def meet(V,F,p,q,far=.003):
    """corners of q that lie on corners of p: [(corner of q, corner of p)...]"""
    a,b=np.unique(F[p["f"]][:,:,0]),np.unique(F[q["f"]][:,:,0]); D=np.linalg.norm(V[b][:,None]-V[a][None],axis=2); k=D.argmin(1); return [(b[i],a[k[i]]) for i in np.nonzero(D.min(1)<far)[0]]
def pair(V,T,F,P,g):
    """two copies, one turned over, that meet along an edge: the left and right half of one panel, built as two pieces"""
    if len(g)!=2: return False
    p,q=P[g[0]],P[g[1]]; c=meet(V,F,p,q) if turn(T,F,p)*turn(T,F,q)<-.6 else []; return len({x for _,x in c})>2 and np.ptp(V[[x for _,x in c]],0).max()>.08
def halves(V,T,F,P,boxes):
    """panels whose two halves lie on one place of the texture, taken apart. half 1 = the one that sees the texture from behind"""
    o=[]
    for p in P:
        if p.get("half") is None and any(np.abs(np.array(b)-p["box"]).max()<.03 for b in boxes):
            u=T[F[p["f"]][:,:,1]]; a,b=u[:,1]-u[:,0],u[:,2]-u[:,0]; neg=(a[:,0]*b[:,1]-a[:,1]*b[:,0])<0
            for h,w in((0,neg),(1,~neg)):
                if w.any(): f=p["f"][w]; v=V[F[f][:,:,0]]; n=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]); k=np.linalg.norm(n,axis=1); o.append(dict(p,f=f,half=h,mid=(v.mean(1)*k[:,None]).sum(0)/max(k.sum(),1e-12),whole=p["mid"]))
        else: o.append(p)
    return o
def place(P,x):
    """tile of every panel"""
    gx,gy=x["grid"]; W=[i for i,p in enumerate(P) if p.get("half") is None]; num=np.zeros(len(P),int); Q=[P[i] for i in W]; num[W]=spread(Q,same(Q)) if Q else 0
    H=[i for i,p in enumerate(P) if p.get("half") is not None]
    for h in(0,1):
        I=[i for i in H if P[i]["half"]==h]; Q=[dict(P[i],mid=P[i]["whole"]) for i in I]
        if Q: num[I]=2*spread(Q,same(Q))+h
    return num%(gx*gy)
def same(P):
    """groups of panels on the same place of the texture"""
    G=[]
    for i,p in enumerate(P):
        for g in G:
            if np.abs(P[g[0]]["box"]-p["box"]).max()<.004: g.append(i); break
        else: G.append([i])
    return G
def cloth(tex,V,T,F,p):
    """m2 of printed cloth in a panel"""
    uv=T[F[p["f"]][:,:,1]].copy(); uv[...,1]=1-uv[...,1]; c=(uv-p["shift"]).mean(1); N=tex.N; x=np.clip((c*N).astype(int),0,N-1); v=V[F[p["f"]][:,:,0]]; a=np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=1)/2; return float((a*tex.m[x[:,1],x[:,0],0]).sum())
def spread(P,G):
    """number of each copy, counted along the row they stand in. Parts of one pouch get the same number."""
    num=np.zeros(len(P),int); done=[]
    for g in sorted(G,key=lambda g:-sum(P[i]["area"] for i in g)):
        if len(g)<2: continue
        M=np.array([P[i]["mid"] for i in g]); hit=None
        for h in done:
            if len(h)!=len(g): continue
            D=np.linalg.norm(M[:,None]-np.array([P[i]["mid"] for i in h])[None],axis=2); k=D.argmin(1)
            if len(set(k))==len(g) and D.min(1).mean()<.12 and (hit is None or D.min(1).mean()<hit[0]): hit=(D.min(1).mean(),[num[h[j]] for j in k])
        if hit: num[g]=hit[1]
        else:
            C=M-M.mean(0); ax=np.linalg.svd(C,full_matrices=False)[2][0]; ax=ax*np.sign(ax[np.abs(ax).argmax()]); num[np.array(g)[np.argsort(C@ax,kind="stable")]]=np.arange(len(g)); done.append(g)
    return num
VIEWS=np.array([(np.cos(a)*np.cos(b),np.sin(a)*np.cos(b),np.sin(b)) for b in(0,.6,-.6) for a in np.arange(12)*np.pi/6])
def beside(V,F,P,g):
    """which copies a player sees at the same time: close together, and from one place a good part of both shows. (The mean direction is no use: cloth that goes all around a pouch has none.)"""
    S=[]; W=[]
    for i in g: v=V[F[P[i]["f"]][:,:,0]]; n=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]); S.append(np.maximum(n@VIEWS.T,0).sum(0)/max(np.linalg.norm(n,axis=1).sum(),1e-12)); q=v.reshape(-1,3); W.append(q[::max(1,len(q)//150)])
    o=np.eye(len(g),dtype=bool)
    for i in range(len(g)):
        for j in range(i): o[i,j]=o[j,i]=np.minimum(S[i],S[j]).max()>SEEN and (np.linalg.norm(P[g[i]]["mid"]-P[g[j]]["mid"])<NEAR or np.linalg.norm(W[i][:,None]-W[j][None],axis=2).min()<GAP)
    return o
def grid(n): return (1,1) if n<2 else (2,1) if n==2 else (2,2)
def plan(key,say=True):
    C=piece.config(key); u=geo.info(key); out={}; drop,worn=geo.models(u,C); tx={}
    for n in piece.todo(C): tx[C["all"][n-1]]=piece.Tex(key,n,shade=False)
    for name,t in tx.items():
        best=1; why=[]; split=[]
        for m in(drop,worn):
            if m is None or name not in m[1]: continue
            V,T,F,_=geo.load(m[0],[i for i,x in enumerate(m[1]) if x==name]); P=parts(V,T,F)
            for g in same(P):
                p=P[g[0]]; u_=T[F[p["f"]][:,:,1]]; a,b=u_[:,1]-u_[:,0],u_[:,2]-u_[:,0]; d=a[:,0]*b[:,1]-a[:,1]*b[:,0]
                if abs(d.sum())<.8*np.abs(d).sum() and cloth(t,V,T,F,p)>SPLIT:
                    if not any(np.abs(np.array(b)-p["box"]).max()<.004 for b in split): split.append(p["box"].round(5).tolist())
                    best=max(best,2*min(len(g),2)); continue
                if pair(V,T,F,P,g) and cloth(t,V,T,F,p)>SPLIT/2:
                    if not any(np.abs(np.array(b)-p["box"]).max()<.004 for b in split): split.append(p["box"].round(5).tolist())
                    best=max(best,2); continue
                if len(g)<2 or cloth(t,V,T,F,P[g[0]])<CLOTH: continue
                near=beside(V,F,P,g); k=int(near.sum(1).max())
                if k>1: why.append((k,round(P[g[0]]["area"]*1e4))); best=max(best,len(g) if k>2 else 2 if len(g)==2 else len(g))
        g=grid(best); tile=min(t.N,4096//max(g))
        if g!=(1,1): out[name]=dict(grid=g,tile=tile,split=split,n=C["all"].index(name)+1)
        if say: print(key,name,t.N,"grid",g,"| mirrored halves:",len(split),"| copies side by side (count, cm2):",sorted(why,reverse=True)[:8])
    return out,tx
def sync(key):
    """an old plan file is replaced when the settings of the piece changed since. Returns whether its tile pictures must be painted again"""
    f=PLAN+key+".json"; old=json.load(open(f)) if os.path.exists(f) else {}; new=json.loads(json.dumps(plan(key,False)[0])); g=lambda q:{t:(x["grid"],x["tile"],x["split"]) for t,x in q.items()}
    if g(old)==g(new): return False
    os.makedirs(PLAN,exist_ok=True); json.dump(new,open(f,"w"),indent=1); return bool(new)
def uv_for(path,tex_of,pl,ref=None):
    """new UV per corner of a model (obj order) and the number of tiles shift; ref = finest model of the same kind [(name,mid,box,num)], so that all levels of detail agree"""
    res={}; keep=[]; bad=[]; extra={}
    for name,x in pl.items():
        if name not in tex_of: continue
        V,T,F,_=geo.load(path,[i for i,q in enumerate(tex_of) if q==name]); P=halves(V,T,F,parts(V,T,F),x.get("split",[])); num=place(P,x); gx,gy=x["grid"]
        if ref:
            K=[r for r in ref if r[0]==name]; M=np.array([r[1] for r in K]); B=np.array([r[2] for r in K])
            for i,p in enumerate(P):
                if p.get("half") is not None and sum(q.get("half") is not None for q in P)<=2: continue                                         # one mirrored panel: the halves are clear
                d=np.linalg.norm(M-p["mid"],axis=1)+4*np.maximum(np.abs(B[:,:2]+B[:,2:]-p["box"][:2]-p["box"][2:]).max(1)/2-.02,0); num[i]=K[int(d.argmin())][3]
        taken={}
        for p,k in zip(P,num):
            k=int(k)%(gx*gy); keep.append((name,p["mid"],p["box"],k)); c=np.unique(F[p["f"]][:,:,1]); uv=T[c].copy(); uv[:,1]=1-uv[:,1]; uv-=p["shift"]
            over=max(-uv.min(),uv.max()-1)
            if over>.004: bad.append((name,round(float(over),3),round(p["area"]*1e4)))
            uv=np.clip(uv,.0005,.9995); uv=(uv+[k%gx,k//gx])/[gx,gy]; uv[:,1]=1-uv[:,1]
            for i,q in zip(c,uv):
                i=int(i)
                if i in taken and taken[i]!=(k,p.get("half")):                                                                                   # corner on the middle line: the second half needs one of its own
                    for f in p["f"]:
                        if i in F[f][:,1]: extra.setdefault((name,int(f)),{})[i]=q
                else: res[i]=q; taken[i]=(k,p.get("half"))
    return res,keep,bad,extra
def used(key,pl,tx,name,C,u):
    """which places of each tile a copy really uses: bool picture per tile"""
    x=pl[name]; gx,gy=x["grid"]; N=x["tile"]; S=[np.zeros((N,N),bool) for _ in range(gx*gy)]
    from PIL import ImageDraw
    for m in geo.models(u,C):
        if m is None: continue
        V,T,F,_=geo.load(m[0],[i for i,q in enumerate(m[1]) if q==name]); P=halves(V,T,F,parts(V,T,F),x.get("split",[])); num=place(P,x)
        for k in range(gx*gy):
            im=Image.new("L",(N,N)); d=ImageDraw.Draw(im)
            for p,j in zip(P,num):
                if j%(gx*gy)==k:
                    for t in T[F[p["f"]][:,:,1]]: q=t.copy(); q[:,1]=1-q[:,1]; d.polygon([tuple(a) for a in (q-p["shift"])*N-.5],fill=1,outline=1)
            S[k]|=np.array(im)>0
    near={}                                                                                                        # the coarser models seen from afar may use a copy from another tile
    for skin,m in zip((False,True),geo.models(u,C)):
        if m: near[skin]=uv_for(m[0],m[1],{name:x})[1]
    for r in u["renderers"]:
        f=R+f"source/pieces/{key}/{r['mesh']}.obj"
        if not r["mesh"] or "lod1" not in r["mesh"].lower() or "shadow" in r["mesh"].lower() or r["skin"] not in near or not os.path.exists(f): continue
        q=[(u["materials"].get(z,{"tex":{}})["tex"].get("_MainTex") or [None])[0] for z in r["materials"]]
        if name not in q: continue
        V,T,F,_=geo.load(f,[i for i,z in enumerate(q) if z==name]); new=uv_for(f,q,{name:x},near[r["skin"]])[0]; U=T.copy(); [U.__setitem__(i,z) for i,z in new.items()]; U[:,1]=1-U[:,1]; U*=[gx*N,gy*N]; im=Image.new("L",(gx*N,gy*N)); d=ImageDraw.Draw(im)
        for t in U[F[:,:,1]]: d.polygon([tuple(a) for a in t-.5],fill=1,outline=1)
        A=np.array(im)>0
        for k in range(gx*gy): S[k]|=A[(k//gx)*N:(k//gx+1)*N,(k%gx)*N:(k%gx+1)*N]
    from PIL import ImageFilter
    return [np.array(Image.fromarray((s*255).astype("uint8")).filter(ImageFilter.MaxFilter(25)))>0 for s in S]
def twin(t,boxes):
    """adds the second half of every mirrored panel to the list of panels: {panel: its other half}"""
    o={}
    for n,p in enumerate(list(t.P)):
        if not any(np.abs(np.array(b)-p["box"]).max()<.03 for b in boxes): continue
        u=t.T[t.F[p["f"]][:,:,1]]; a,b=u[:,1]-u[:,0],u[:,2]-u[:,0]; neg=(a[:,0]*b[:,1]-a[:,1]*b[:,0])<0
        if neg.all() or not neg.any():                                                                          # two pieces that meet: the other one is not in the list (same place of the texture), it is added from the model
            Q=parts(t.V,t.T,t.F); fs=set(p["f"]); G=next((g for g in same(Q) if any(fs&set(Q[i]["f"]) for i in g)),[]); me=next((i for i in G if fs&set(Q[i]["f"])),None); e=next((Q[i] for i in G if i!=me and pair(t.V,t.T,t.F,Q,[me,i])),None)
            if e is None: print("no second half found:",n,len(G)); continue
            t.V=t.V.copy()
            for a,b in meet(t.V,t.F,p,e): t.V[a]=t.V[b]                                                            # joined corners: the print goes on
            f0,f1=(p["f"],e["f"]) if neg.all() else (e["f"],p["f"]); q=dict(p); z=geo.measure(t.V,t.T,t.F,f1); q.update(f=f1,du=z["du"],dv=z["dv"],of=n,flip=True); z=geo.measure(t.V,t.T,t.F,f0); p.update(f=f0,du=z["du"],dv=z["dv"]); [w.update(shift=np.floor((lambda b:(b[:2]+b[2:])/2)(geo.measure(t.V,t.T,t.F,w['f'])['box']))) for w in(p,q)]; t.P.append(q); o[n]=len(t.P)-1; continue
        q=dict(p); z=geo.measure(t.V,t.T,t.F,p["f"][~neg]); q.update(f=p["f"][~neg],du=z["du"],dv=z["dv"],of=n,flip=True); z=geo.measure(t.V,t.T,t.F,p["f"][neg]); p.update(f=p["f"][neg],du=z["du"],dv=z["dv"]); t.P.append(q); o[n]=len(t.P)-1
    return o
def places(key,t,x,C,u):
    """for "wrap": where each texel of each tile sits on the model (m), from the dropped model"""
    m=geo.models(u,C)[0]; V,T,F,_=geo.load(m[0],[i for i,q in enumerate(m[1]) if q==t.name]); P=halves(V,T,F,parts(V,T,F),x["split"] if x else []); g=x["grid"][0]*x["grid"][1] if x else 1; num=place(P,x) if x else np.zeros(len(P),int); N=t.N; O=[]
    for k in range(g):
        A=np.full((N,N,3),np.nan,np.float32)
        for p,j in zip(P,num):
            if j%g!=k: continue
            uv=T[F[p["f"]][:,:,1]].copy(); uv[...,1]=1-uv[...,1]; uv=(uv-p["shift"])*N-.5
            for q,c in zip(uv,V[F[p["f"]][:,:,0]]):
                x0,y0=np.maximum(np.floor(q.min(0)).astype(int)-1,0); x1,y1=np.minimum(np.ceil(q.max(0)).astype(int)+2,N)
                e,f=q[1]-q[0],q[2]-q[0]; d=e[0]*f[1]-e[1]*f[0]
                if abs(d)<1e-9 or x1<=x0 or y1<=y0: continue
                X,Y=np.meshgrid(np.arange(x0,x1)-q[0][0],np.arange(y0,y1)-q[0][1]); a=(X*f[1]-Y*f[0])/d; b=(e[0]*Y-e[1]*X)/d; h=1.01/np.sqrt(abs(d)); w=(a>-h)&(b>-h)&(a+b<1+h)
                A[y0:y1,x0:x1][w]=c[0]+a[w][:,None]*(c[1]-c[0])+b[w][:,None]*(c[2]-c[0])
        A=A[t.near]; O.append(A)
    return O
def wrapped(t,POS,now):
    """print laid over the whole piece at once, by the place on the model: no seams at all. "dome": from the top down, for a shell. "ring": around the wearer, for a face guard"""
    how=t.M["wrap"]; use=t.m[...,0]>.02; pt=np.concatenate([A[use&~np.isnan(A[...,0])][::50] for A in POS]); lo,hi=pt.min(0),pt.max(0); c=(lo+hi)/2
    if how=="dome": c[2]=hi[2]-(hi[:2]-lo[:2]).mean()/2
    R=float(np.linalg.norm((pt-c)[:,:3 if how=="dome" else 2],axis=1).mean())
    def flat(A):
        d=A-c; h=np.linalg.norm(d[...,:2],axis=-1)+1e-9
        if how=="dome": r=R*np.arctan2(h,d[...,2]); return np.stack([d[...,0]/h*r,d[...,1]/h*r],-1)
        return np.stack([R*np.arctan2(d[...,0],d[...,1]*FRONT),-d[...,2]],-1)
    FRONT=-1 if how=="ring" and pt[np.abs(pt[:,0]-c[0])<.02][:,1].mean()<c[1] else 1
    f=flat(pt); fl,fh=f.min(0),f.max(0)
    def cloth(name):
        PAT,PXM,tile=piece.sheet(name); H,W=PAT.shape[:2]; r=np.random.default_rng(sum(map(ord,t.key+name))+t.M.get("seed",0)); room=np.array([W,H])-(fh-fl)*PXM; o=r.random(2)*np.maximum(room,0)-fl*PXM
        if (room<0).any() and not tile: print("print too small for",t.key,name,(room/PXM*100).round())
        out=np.zeros((t.N,t.N,3),np.float32); A=POS[now[0]]; ok=use&~np.isnan(A[...,0]); q=np.nan_to_num(flat(A))*PXM+o; gy,gx=np.gradient(q,axis=(0,1)); lim=3*PXM*t.P[0]["k"]/t.N; big=lambda g:(np.abs(g).max(-1)>lim)[...,None]; gy=np.where(big(gy),0,gy)[ok]; gx=np.where(big(gx),0,gx)[ok]; q=q[ok]; acc=0
        fold=(lambda v,n:v%n) if tile else (lambda v,n:np.where((v//n)%2,n-1-v%n,v%n))
        for a in(-.33,0,.33):
            for b in(-.33,0,.33): z=np.floor(q+a*gx+b*gy).astype(int); acc=acc+PAT[fold(z[:,1],H),fold(z[:,0],W)].astype(np.float32)
        out[ok]=acc/9/255; return out
    return cloth
def paint(key,ns,looks):
    pl,tx=plan(key,False); C=piece.config(key); u=geo.info(key); os.makedirs(PLAN,exist_ok=True); json.dump(pl,open(PLAN+key+".json","w"),indent=1)
    for name,x in pl.items():
        if ns and x["n"] not in ns: continue
        t=piece.Tex(key,x["n"]); gx,gy=x["grid"]; S=used(key,pl,tx,name,C,u); s0=t.M.get("seed",0); t.M.pop("cuts",None); t.calm=lambda *_:None                         # every copy has a tile of its own: no need to hide repeats in a plain piece of print
        twins=twin(t,x.get("split",[])); cuts0=t.cuts; now=[0]
        def cuts(PXM,size,tile,seed,low):
            A=cuts0(PXM,size,tile,seed+977*now[0],low); wa=t.warp
            if twins: B=cuts0(PXM,size,tile,seed+977*(now[0]//2),low); wb=t.warp
            for n,w in twins.items():
                A[n+1]=B[(w if now[0]%2 else n)+1]; wa.pop(n+1,None); h=wb.get((w if now[0]%2 else n)+1)
                if h: wa[n+1]=h
            t.warp=wa
            return A
        t.cuts=cuts
        if t.M.get("wrap"):
            laid=wrapped(t,places(key,t,x,C,u),now); own=t.cloth; side=np.isin(t.own,[i+1 for i in t.M.get("wrap_but",())])[t.near]      # "wrap_but": panels with an ordinary piece of print (ear flaps: below the widest point a dome squeezes the print)
            t.cloth=(lambda name:np.where(side[...,None],own(name),laid(name))) if side.any() else laid
        for look in looks:
            A=None
            for k in range(gx*gy):
                f=piece.OUT+piece.draft(C,key,look,x["n"]); tmp=f.replace(".png",f"_t{k}.png")
                now[0]=k; d=piece.draft; piece.draft=lambda *_:os.path.basename(tmp)
                try: t.make(look)
                finally: piece.draft=d
                im=Image.open(tmp); im.load(); os.remove(tmp)
                a=np.array(im.convert("RGBA").resize((x["tile"],)*2,Image.LANCZOS) if im.width!=x["tile"] else im.convert("RGBA"))
                if A is None: A=np.zeros((gy*x["tile"],gx*x["tile"],4),np.uint8)
                if k or 1: a=a.copy(); a[~S[k]]=np.median(a[S[k]][::97],0) if S[k].any() else 0                # unused places plain: small download
                A[(k//gx)*x["tile"]:(k//gx+1)*x["tile"],(k%gx)*x["tile"]:(k%gx+1)*x["tile"]]=a
            g=piece.OUT+piece.draft(C,key,look,x["n"]).replace(".png","_tiles.png"); Image.fromarray(A).save(g); print("painted",os.path.basename(g),A.shape)
def assemble(key,tmp,looks,worn=False,big=True):
    """model with all its textures on one sheet: <tmp>m.obj, <tmp>normal.png, <tmp><look>.png"""
    pl=json.load(open(PLAN+key+".json")) if os.path.exists(PLAN+key+".json") else {}; C=piece.config(key); u=geo.info(key); m=geo.models(u,C)[worn]; n=len(C["all"]); tag=lambda i:"" if n==1 else f"__{i}"; cell=1024 if n>1 else 4096 if big else 2048; cols=int(np.ceil(n**.5)); rows=-(-n//cols); W,H=cols*cell,rows*cell; M=geo.turn(key,u,C) if worn else np.eye(3)
    new,_,bad,ex=uv_all(m,pl); print("over the edge:",bad[:5]); L=["g x"]; o=[0,0]
    for g,t in enumerate(m[1]):
        if t not in C["all"]: continue
        V,T,F,_=geo.load(m[0],[g]); V=V@M.T; i=C["all"].index(t); x0,y0=(i%cols)*cell,(i//cols)*cell; U=T.copy()
        if t in pl: [U.__setitem__(k,v) for k,v in new[t].items()]; U[:,1]=1-U[:,1]
        else:
            U[:,1]=1-U[:,1]
            for p in parts(V,T,F): c=np.unique(F[p["f"]][:,:,1]); U[c]-=p["shift"]
        sub=sum(1 for h in range(g) if m[1][h]==t); before=sum(len(geo.load(m[0],[h])[2]) for h in range(g) if m[1][h]==t) if sub else 0
        for (nm,f),z in ex.items():
            if nm==t and before<=f<before+len(F):
                for i,q in z.items(): U=np.vstack([U,[q[0],1-q[1]]]); F[f-before][F[f-before][:,1]==i,1]=len(U)-1
        U=np.clip(U,.0003,.9997); U=np.stack([(x0+U[:,0]*cell)/W,1-(y0+U[:,1]*cell)/H],1); q=np.unique(F[:,:,0]); L+=["v %.6f %.6f %.6f"%tuple(v) for v in V]+["vt %.6f %.6f"%tuple(b) for b in U]+["f "+" ".join(f"{a+1+o[0]}/{b+1+o[1]}" for a,b in f) for f in F]; o[0]+=len(V); o[1]+=len(U)
    open(tmp+"m.obj","w",newline="\n").write("\n".join(L)+"\n"); fs=[]
    for c in["normal"]+looks:
        A=Image.new("RGB",(W,H))
        for i,t in enumerate(C["all"]):
            f=piece.OUT+piece.draft(C,key,c,i+1); T_=t in pl and c in CAMOS
            if T_: f=f.replace(".png","_tiles.png")
            elif c=="normal" or not os.path.exists(f): f=piece.OUT+f"_{key}{tag(i+1)}_{'normal' if c=='normal' else 'original'}.png"
            q=Image.open(f).convert("RGB")
            if t in pl and not T_: gx,gy=pl[t]["grid"]; z=Image.new("RGB",(cell,cell)); s=q.resize((cell//gx,cell//gy),Image.LANCZOS); [z.paste(s,(a*cell//gx,b*cell//gy)) for a in range(gx) for b in range(gy)]; q=z
            k=next(z for z in u["materials"].values() if (z["tex"].get("_MainTex") or [""])[0]==t)["colors"].get("_Color",[1,1,1])[:3]; q=q.resize((cell,cell),Image.LANCZOS)
            if c!="normal" and k!=[1,1,1]: q=Image.merge("RGB",[b.point(lambda v,w=w:int(v*w+.5)) for b,w in zip(q.split(),k)])
            A.paste(q,((i%cols)*cell,(i//cols)*cell))
        A.save(tmp+c+".png",compress_level=1); fs.append(tmp+c+".png")
    return tmp+"m.obj",fs,C
def view(key,out,looks,worn=False):
    """like gear/sheet.py, with tiles"""
    obj,fs,C=assemble(key,piece.OUT+f"_{key}_{out}_",looks,worn)
    r=paths.render(*[obj,fs[0],piece.OUT+f"{key}_{out}.png",str(C["angle"])]+fs[1:]); print(r.stdout[-300:],r.stderr[-300:]); [os.remove(f) for f in fs+[obj]]
def uv_all(m,pl,ref=None):
    new={}; keep=[]; bad=[]; ex={}
    for t in pl:
        if t in m[1]: a,b,c,e=uv_for(m[0],m[1],{t:pl[t]},ref); new[t]=a; keep+=b; bad+=c; ex.update(e)
    return new,keep,bad,ex
if __name__=="__main__":
    key,what,*a=sys.argv[1:]; C=piece.config(key)
    if what=="plan": plan(key)
    elif what=="paint": paint(key,None if a[0]=="all" else [int(a[0])],[c for c in C["colors"] if c in CAMOS] if a[1]=="all" else a[1].split(","))
    elif what=="view": view(key,a[0],a[1:],a[0].startswith("worn"))
