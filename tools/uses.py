"""Reads a piece of gear out of the game: meshes, textures, and which mesh, material and place uses which texture.   Only reads the game.
uses.py <key> ...        export to <work>/source/pieces/<key>/ and <work>/source/pieces/<key>/uses.json, prints the overview
uses.py <key> look       only prints the overview, writes nothing ("all" instead of a key: every piece in gear/*.json)
Meshes that sit in another bundle (Osprey, RBAV, Bagariy: cr_commando_mesh) are found through the manifest of the game. A mesh that cannot be read is named under "notes", never fatal."""
import sys,os,json,glob,collections,UnityPy
from paths import WORK as R,WINDOWS as E,PIECES
def pieces():
    P={}
    for f in sorted(glob.glob(PIECES+"*.json")): P.update({k:v for k,v in json.load(open(f,encoding="utf8")).items() if isinstance(v,dict) and "bundle" in v})
    return P
def world(t):
    """4x4 matrix of a transform in the prefab"""
    import numpy as np
    M=np.eye(4)
    while t is not None:
        p,q,s=t.m_LocalPosition,t.m_LocalRotation,t.m_LocalScale; x,y,z,w=q.x,q.y,q.z,q.w
        r=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])*[s.x,s.y,s.z]
        L=np.eye(4); L[:3,:3]=r; L[:3,3]=[p.x,p.y,p.z]; M=L@M; t=t.m_Father.read() if t.m_Father.m_PathID else None
    return M
class Outside:
    """objects in the bundles this one depends on"""
    def __init__(s,bundle):
        J=json.load(open(E+"Windows.json",encoding="utf8")); s.deps=next((v.get("Dependencies",[]) for k,v in J.items() if k.lower()==bundle.lower()),[]); s.env=None
    def find(s,cab,pid):
        if s.env is None: s.env={}; [s.env.setdefault(getattr(a,"name","").lower(),(a,d)) for d in s.deps if os.path.exists(E+d) and not d.endswith("shaders") for a in UnityPy.load(E+d).assets]
        a,d=s.env.get(cab.split("/")[-1].lower(),(None,None)); return (a.objects.get(pid),d) if a else (None,None)
def read(key,write=True):
    P=pieces()[key]; env=UnityPy.load(E+P["bundle"]); O=list(env.objects); by={o.path_id:o for o in O}; D=R+f"source/pieces/{key}/"; u=dict(key=key,bundle=P["bundle"],textures={},materials={},renderers=[],notes=[]); out=Outside(P["bundle"])
    if write: os.makedirs(D,exist_ok=True)
    def ext(o,p): return getattr(o.assets_file.externals[p.m_FileID-1],"path","?")
    def nm(o,p):
        if not p or not p.m_PathID: return None
        if p.m_FileID or o.assets_file is not O[0].assets_file:
            q,d=out.find(ext(o,p) if p.m_FileID else o.assets_file.name,p.m_PathID)                                              # textures of the IOTV and 6B13 sit in a bundle of their own
            if q is None or q.type.name!="Texture2D" or d in("cubemaps",): return f"<outside {ext(o,p) if p.m_FileID else o.assets_file.name}>"
            x=q.read()
            if x.m_Name not in u["textures"]:
                u["textures"][x.m_Name]=dict(size=[x.m_Width,x.m_Height],format=str(x.m_TextureFormat).split(".")[-1],count=1,outside=d)
                if write: x.image.save(D+x.m_Name.replace("/","_")+".png")
            return x.m_Name
        return by[p.m_PathID].read().m_Name if p.m_PathID in by else "?"
    n=collections.Counter()
    for o in O:
        if o.type.name=="Texture2D":
            x=o.read(); n[x.m_Name]+=1; u["textures"][x.m_Name]=dict(size=[x.m_Width,x.m_Height],format=str(x.m_TextureFormat).split(".")[-1])
            if write: x.image.save(D+x.m_Name.replace("/","_")+".png")
    for k,v in n.items(): u["textures"][k]["count"]=v
    more=[]
    for o in O:                                                                            # materials in another bundle
        if o.type.name in("MeshRenderer","SkinnedMeshRenderer"):
            for m in o.read().m_Materials:
                if m.m_FileID and m.m_PathID: q,d=out.find(ext(o,m),m.m_PathID); more+=[q] if q is not None and q.path_id not in [z.path_id for z in more] else []
    for o in O+more:
        if o.type.name=="Material":
            m=o.read(); S=m.m_SavedProperties; t={}
            for k,e in S.m_TexEnvs:
                x=nm(o,e.m_Texture)
                if x: t[k]=[x,round(e.m_Scale.x,4),round(e.m_Scale.y,4),round(e.m_Offset.x,4),round(e.m_Offset.y,4)]
            u["materials"][str(o.path_id)]=dict(name=m.m_Name,tex=t,colors={k:[round(getattr(v,c),3) for c in"rgba"] for k,v in S.m_Colors if "olor" in k or "int" in k},floats={k:round(v,3) for k,v in S.m_Floats if k in("_Glossiness","_Specularness","_Cutoff","_MainTex_Strength")})
    meshes={}
    def mesh(o,where=""):
        if o.path_id in meshes: return meshes[o.path_id]
        x=o.read(); name=x.m_Name; name+="" if name not in meshes.values() else f"~{o.path_id&0xffff}"; meshes[o.path_id]=name
        try: s=x.export()
        except Exception as e: s=e
        if not isinstance(s,str) or "\nf " not in s: u["notes"].append(f"mesh {name} unreadable ({str(s)[:60]!r}, vertices {x.m_VertexData.m_VertexCount})"); return name
        if where: u["notes"].append(f"mesh {name} comes from {where}")
        if write: open(D+name+".obj","w",newline="\n").write(s)
        return name
    for o in O:
        if o.type.name=="Mesh": mesh(o)
    for o in O:
        if o.type.name in("MeshRenderer","SkinnedMeshRenderer"):
            r=o.read(); g=r.m_GameObject.read(); p=None; tr=None; src=o
            for c in g.m_Component:
                c=c.component if hasattr(c,"component") else c[1]; q=by.get(c.m_PathID)
                if q is None: continue
                if q.type.name=="MeshFilter": p=q.read().m_Mesh; src=q
                if q.type.name=="Transform": tr=q.read()
            if o.type.name[0]=="S": p=r.m_Mesh; src=o
            me=None
            if p and p.m_PathID:
                if p.m_FileID: q,d=out.find(ext(src,p),p.m_PathID); me=mesh(q,d.split("/")[-1]) if q is not None else None
                else: me=meshes.get(p.m_PathID)
            if me is None: u["notes"].append(f"renderer {g.m_Name}: mesh not found ({nm(src,p)})")
            u["renderers"].append(dict(obj=g.m_Name,mesh=me,skin=o.type.name[0]=="S",materials=[str(m.m_PathID) for m in r.m_Materials],matrix=world(tr).round(5).tolist() if tr is not None else None))
    if write: json.dump(u,open(D+"uses.json","w",encoding="utf8"),indent=1)
    return u
def tell(u):
    print("=====",u["key"],u["bundle"].split("/")[-1])
    for k,t in u["textures"].items():
        if t["count"]>1: print("  TEX",k,f"!! exists {t['count']} times")
    for i,m in u["materials"].items(): print("  MAT",m["name"],"|",(m["tex"].get("_MainTex") or ["-"])[0],"" if (m["tex"].get("_MainTex") or [0,1,1,0,0])[1:]==[1,1,0,0] else "SCALED","|",{k:c for k,c in m["colors"].items() if k in("_Color","_BaseTintColor","_TintColor") and c[:3]!=[1,1,1]} or "")
    for r in u["renderers"]: print("  REN",r["obj"],"| mesh",r["mesh"],"skin" if r["skin"] else "drop","| materials",len(r["materials"]))
    for n in u["notes"]: print("  NOTE",n)
if __name__=="__main__":
    a=sys.argv[1:]; w="look" not in a; a=[x for x in a if x!="look"]
    for k in(pieces() if a==["all"] else a):
        try: tell(read(k,w))
        except Exception as e: print("=====",k,"FAILED",repr(e)[:300])
