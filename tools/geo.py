"""Models of a piece: loading, sewn panels (UV islands), and which model is the dropped and which the worn one (from <work>/source/pieces/<key>/uses.json).
geo.py <key> ...   sizes of both models and how the worn one is turned against the dropped one"""
import json,numpy as np
from paths import WORK as R
def load(path,groups=None):
    """groups: only the faces of these submeshes (0, 1, ... = place in the list of materials of the renderer)"""
    V=[];T=[];F=[];G=[]; n=-2                           # the first "g" line names the model, the next ones its submeshes
    for l in open(path):
        p=l.split()
        if not p: continue
        if p[0]=="g": n+=1
        elif p[0]=="v": V.append([float(x) for x in p[1:4]])
        elif p[0]=="vt": T.append([float(x) for x in p[1:3]])
        elif p[0]=="f" and(groups is None or n in groups):
            q=[[int(y)-1 for y in x.split("/")[:2]] for x in p[1:]]; F+=[[q[0],q[i],q[i+1]] for i in range(1,len(q)-1)]; G+=[n]*(len(q)-2)
    return np.array(V),np.array(T),np.array(F,int).reshape(-1,3,2),np.array(G,int)
def normals(path): return np.array([[float(x) for x in l.split()[1:4]] for l in open(path) if l.startswith("vn ")])
def islands(T,F,G=None):
    """list of face-index arrays, one per UV island (faces of one submesh that share UV corners)"""
    K=np.round(T,5); K=K if G is None else K; _,lab=np.unique(K,axis=0,return_inverse=True); lab=lab.ravel(); m=lab.max()+1; par=list(range(m*((0 if G is None else G.max())+1)))
    def root(a):
        while par[a]!=a: par[a]=par[par[a]]; a=par[a]
        return a
    L=lab[F[:,:,1]]+(0 if G is None else (G*m)[:,None])
    for a,b,c in L: a=root(a); b=root(b); par[b]=a; par[root(c)]=a
    g={}
    for n,f in enumerate(L): g.setdefault(root(f[0]),[]).append(n)
    return [np.array(x) for x in g.values()]
def connected(V,F,g):
    """splits a UV island into pieces that hang together in space (several copies of a pouch laid on the same place of the texture)"""
    _,at=np.unique(np.round(V,5),axis=0,return_inverse=True); at=at.ravel(); par={}
    def root(a):
        while par.setdefault(a,a)!=a: par[a]=par[par[a]]; a=par[a]
        return a
    for f in g: a,b,c=(root(x) for x in at[F[f][:,0]]); par[root(b)]=a; par[root(c)]=a
    o={}
    for f in g: o.setdefault(root(at[F[f][0,0]]),[]).append(f)
    return [np.array(x) for x in o.values()]
def measure(V,T,F,g):
    """uv box (x0,y0,x1,y1, y down), metres per uv unit, world direction of +u and of +v(down), uv area, mirrored share (-1..1), area in m2"""
    v=V[F[g][:,:,0]]; u=T[F[g][:,:,1]].copy(); u[...,1]=1-u[...,1]
    e1,e2=v[:,1]-v[:,0],v[:,2]-v[:,0]; d1,d2=u[:,1]-u[:,0],u[:,2]-u[:,0]; det=d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0]; A=np.linalg.norm(np.cross(e1,e2),axis=1).sum(); B=np.abs(det).sum(); s=np.sign(det)[:,None]
    du=((e1*d2[:,1:2]-e2*d1[:,1:2])*s).sum(0); dv=((e2*d1[:,0:1]-e1*d2[:,0:1])*s).sum(0); n=lambda x:x/(np.linalg.norm(x)+1e-12)
    return dict(box=np.r_[u.min((0,1)),u.max((0,1))],k=(A/max(B,1e-12))**.5,du=n(du),dv=n(dv),B=B/2,sign=det.sum()/max(B,1e-12),area=A/2)
def info(key): return json.load(open(R+f"source/pieces/{key}/uses.json",encoding="utf8"))
def models(u,C=None):
    """[dropped, worn] as (obj path, [texture per submesh])"""
    o=[]
    for skin in(False,True):
        r=[r for r in u["renderers"] if r["skin"]==skin and r["mesh"] and not any(x in r["obj"].lower() for x in("lod1","lod2","lod3","shadow"))]; name=(C or {}).get("worn" if skin else "obj")
        if name: r=[q for q in r if q["mesh"]==name] or r
        o.append((R+f"source/pieces/{u['key']}/{r[0]['mesh']}.obj",[(u["materials"].get(m,{"tex":{}})["tex"].get("_MainTex") or [None])[0] for m in r[0]["materials"]]) if r else None)
    return o
def turn(key,u=None,C=None):
    """3x3 rotation that puts the worn model the same way up as the dropped one (from corners both have at the same place in the texture)"""
    d,w=models(u or info(key),C)
    if w is None: return np.eye(3)
    a,b=({} for _ in"ab")
    for (f,tex),o in((d,a),(w,b)):
        V,T,F,G=load(f)
        for g in range(G.max()+1):
            q=F[G==g].reshape(-1,2)
            for v,t in q[::3]: o.setdefault((tex[g] if g<len(tex) else g,*np.round(T[t],3)),[]).append(V[v])
    k=[x for x in a if x in b and np.ptp(a[x],0).max()<.02 and np.ptp(b[x],0).max()<.02]                # only places used once
    if len(k)<30: return np.eye(3)
    A=np.array([a[x][0] for x in k]); B=np.array([b[x][0] for x in k]); A-=np.median(A,0); B-=np.median(B,0); U,S,W=np.linalg.svd(B.T@A); D=np.diag([1,1,np.sign(np.linalg.det(W.T@U.T))]); return W.T@D@U.T
if __name__=="__main__":
    import sys
    for key in sys.argv[1:]:
        u=info(key); d,w=models(u); x=lambda m:np.ptp(load(m[0])[0],axis=0).round(2).tolist(); M=turn(key,u); print(f"{key:18s} dropped {x(d)} worn {x(w)} turn",np.round(M,1).tolist())
