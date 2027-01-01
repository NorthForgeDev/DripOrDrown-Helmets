"""Writes the model files of the gear mods. Only reads the game.
color bundle: our color textures, materials and setup. Everything else stays in the game's own bundle and is pointed to DripOrDrown-Backpacks/tools/build_mod.py).
tile bundle:  one per piece with equal pouches side by side (tiles.py): the models with the new texture places, and normal and gloss maps laid out as tiles. Shared by the camo looks."""
import json,os,sys,hashlib,numpy as np,UnityPy
from UnityPy.streams import EndianBinaryReader
from UnityPy.files.SerializedFile import FileIdentifier
from UnityPy.enums import TextureFormat as TF
from UnityPy.export.Texture2DConverter import image_to_texture2d
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
cab=lambda key:"CAB-"+hashlib.md5(("DripOrDrown:"+key).encode()).hexdigest()
def mips(img):
    out=b""; n=0
    while True:
        b,f=image_to_texture2d(img,TF.BC7); out+=b; n+=1
        if img.width==1 and img.height==1: return out,n,f
        s=(max(1,img.width//2),max(1,img.height//2)); img=Image.merge("RGBA",[c.resize(s,Image.BOX) for c in img.split()])      # every channel on its own, or the shine would weigh the color
def refs(x):
    if isinstance(x,dict):
        if "m_PathID" in x and "m_FileID" in x: yield x
        else:
            for v in x.values(): yield from refs(v)
    elif isinstance(x,(list,tuple)):
        for v in x: yield from refs(v)
def external(f,name):
    x=FileIdentifier.__new__(FileIdentifier); x.temp_empty=""; x.guid=b"\0"*16; x.type=0; x.path=f"archive:/{name}/{name}"; f.externals.append(x); return len(f.externals)
def raw(b,d):
    """bytes of a texture or mesh that sit in the .resS file"""
    s=d["m_StreamData"]
    if not s["size"]: return None
    r=b.files[s["path"].split("/")[-1]]; r.Position=s["offset"]; return r.read(s["size"])
def opened(src):
    e=UnityPy.load(src); b=e.file; old=next(n for n in b.files if not n.endswith(".resS")); return e,b,old,b.files[old],{o.path_id:(o,o.read_typetree()) for o in e.objects}
def save(b,f,old,new,data,dst):
    fl=b.files[old+".resS"].flags if old+".resS" in b.files else 4; r=EndianBinaryReader(data); r.flags=fl; f.name=new
    b.files={new:f,new+".resS":r} if data else {new:f}; os.makedirs(os.path.dirname(dst),exist_ok=True); open(dst,"wb").write(b.save(packer="lz4"))
def maintex(d): return next((dict(v)["m_Texture"] for k,v in d["m_SavedProperties"]["m_TexEnvs"] if k=="_MainTex"),None)
class World:
    """a piece's own bundle (None) and the ones it takes models, materials or textures from (by inner name)"""
    def __init__(s,src,deps=()):
        s.src=src; s.T={None:opened(src)}; s.own=s.T[None][2].lower(); s.deps=[d for d in deps if os.path.basename(d) not in("shaders","cubemaps") and "physicsmaterials" not in d]; s.find={}
        want={x.path.split("/")[-1].lower() for x in s.T[None][3].externals}; s.files={}
        for d in s.deps:
            n=next(n for n in UnityPy.load(d).file.files if not n.endswith(".resS"))
            if n.lower() in want: s.files[n.lower()]=d
    def trees(s,c):
        if c not in s.T: s.T[c]=opened(s.files[c])
        return s.T[c][4]
    def at(s,home,q):
        """(file, number) of what a reference means"""
        if not q or not q["m_PathID"]: return None
        if not q["m_FileID"]: return home,q["m_PathID"]
        c=s.T[home][3].externals[q["m_FileID"]-1].path.split("/")[-1].lower(); return (None if c==s.own else c),q["m_PathID"]
    def get(s,a): return s.trees(a[0]).get(a[1]) if a and (a[0] is None or a[0] in s.files) else None
    def name(s,a): x=s.get(a); return x[1]["m_Name"] if x and x[0].type.name=="Texture2D" else None
def survey(W,names,plan):
    """colors {texture: place in names}, mats {material: name of its color texture}, maps {normal or gloss map of a tiled material: grid}, mesh {model with tiled parts: ([texture per submesh], skinned)}; everything by (file, number)"""
    mats={}; maps={}; mesh={}; colors={}; T=W.trees(None)
    for i,(o,d) in T.items():
        if o.type.name not in("MeshRenderer","SkinnedMeshRenderer"): continue
        ms=[W.at(None,m) for m in d["m_Materials"]]; tx=[]
        for m in ms:
            x=W.get(m); a=W.at(m[0],maintex(x[1])) if x else None; n=W.name(a); tx.append(n)
            if n in names: mats[m]=n; colors[a]=names.index(n)
        if not set(tx)&set(plan): continue
        if o.type.name[0]=="S": p=d["m_Mesh"]
        else: p=next(T[c["component"]["m_PathID"]][1]["m_Mesh"] for c in T[d["m_GameObject"]["m_PathID"]][1]["m_Component"] if c["component"]["m_PathID"] in T and T[c["component"]["m_PathID"]][0].type.name=="MeshFilter")
        L=[p]; late=[]
        if o.type.name[0]=="S":                                                                                      # bags and rigs: other worn models over body armor or a vest, put into the same place by a script
            skins={j for j,(q,x) in T.items() if q.type.name=="MonoBehaviour" and x.get("_skinnedMeshRenderer",{}).get("m_PathID")==i}
            for q,x in T.values():
                if q.type.name=="MonoBehaviour" and isinstance(x.get("Skin"),dict) and x["Skin"].get("m_PathID") in skins and isinstance(x.get("Data"),dict): (L if not p["m_PathID"] else late).extend(v for k,v in x["Data"].items() if k=="Body"); late+=[v for k,v in x["Data"].items() if k!="Body"]
        if o.type.name[0]!="S":                                                                                      # helmets: a second model for heads with hair or a headset, put into the same place by a script
            own={c["component"]["m_PathID"] for c in T[d["m_GameObject"]["m_PathID"]][1]["m_Component"]}
            for q,x in T.values():
                if q.type.name=="MonoBehaviour" and x.get("_meshFilter",{}).get("m_PathID") in own and isinstance(x.get("_data"),dict): L+=[v for v in x["_data"].values() if isinstance(v,dict) and v.get("m_PathID")]
        for p,z in [(p,False) for p in L]+[(p,True) for p in late]:
            if isinstance(p,dict) and p.get("m_PathID"): old=mesh.setdefault(W.at(None,p),(tx,o.type.name[0]=="S",z)); assert old[0]==tx,"one model, two sets of materials"
    for m,n in mats.items():
        if n not in plan: continue
        g=tuple(plan[n]["grid"])
        for k,v in W.get(m)[1]["m_SavedProperties"]["m_TexEnvs"]:
            a=W.at(m[0],v["m_Texture"])
            if k in("_BumpMap","_SpecMap","_GlossMap") and a: assert W.name(a),("map not found",k); assert maps.get(a,g)==g,"one map, two grids"; maps[a]=g
            elif k not in("_MainTex","_Cube","_DecalsTex") and a: print("  note: unknown map",k)
    return colors,mats,maps,mesh
SIZE={0:4,1:2,2:1,3:1,4:2,5:2,6:1,7:1,8:2,9:2,10:4,11:4}
def set_uv(d,data,new):
    """writes new UV (obj corner number = vertex number) into the vertex data of a mesh"""
    vd=d["m_VertexData"]; n=vd["m_VertexCount"]; ch=vd["m_Channels"]; st={}
    for c in ch:
        if c["dimension"]&15: st[c["stream"]]=max(st.get(c["stream"],0),c["offset"]+SIZE[c["format"]]*(c["dimension"]&15))
    c=ch[4]; assert c["dimension"]&15==2 and c["format"] in(0,1) and d["m_MeshCompression"]==0,("uv format",c,d["m_MeshCompression"]); at=0
    for s in range(c["stream"]): at=(at+st[s]*n+15)&~15
    b=np.frombuffer(data,np.uint8).copy(); w=st[c["stream"]]; t=np.float32 if c["format"]==0 else np.float16; z=2*SIZE[c["format"]]; v=b[at:at+w*n].reshape(n,w); uv=v[:,c["offset"]:c["offset"]+z].copy().view(t).reshape(n,2)
    assert max(new)<n; was=uv.copy(); uv=uv.copy(); k=np.array(list(new)); uv[k]=np.array([new[i] for i in k]); v[:,c["offset"]:c["offset"]+z]=uv.view(np.uint8).reshape(n,z); return b.tobytes(),was,uv
def add_corners(d,data,tex,extra):
    """the second half of a mirrored panel gets its own corners on the middle line. extra: {(texture, number of the face among the faces of that texture): {corner: uv}}"""
    if not extra: return data,{}
    vd=d["m_VertexData"]; n=vd["m_VertexCount"]; st={}
    for c in vd["m_Channels"]:
        if c["dimension"]&15: st[c["stream"]]=max(st.get(c["stream"],0),c["offset"]+SIZE[c["format"]]*(c["dimension"]&15))
    assert not d["m_Shapes"]["vertices"] and not d.get("m_Skin") and not d.get("m_VariableBoneCountWeights",{}).get("m_Data"),"shapes or separate skin"
    t=np.uint16 if d["m_IndexFormat"]==0 else np.uint32; ix=np.frombuffer(bytes(d["m_IndexBuffer"]),t).copy(); w=ix.itemsize; new={}; src=[]; count={}
    for s,name in zip(d["m_SubMeshes"],tex):
        assert s["topology"]==0 and s["baseVertex"]==0; a=s["firstByte"]//w; k=count.get(name,0); m=s["indexCount"]//3; count[name]=k+m
        for (nm,f),z in extra.items():
            if nm!=name or not k<=f<k+m: continue
            tri=ix[a+3*(f-k):a+3*(f-k)+3]
            for i,uv in z.items():
                assert i in tri,("face order",i,tri); q=(i,round(float(uv[0]),6),round(float(uv[1]),6))
                if q not in new: new[q]=n+len(src); src.append(i)
                tri[tri==i]=new[q]
        if count[name]>k and any(nm==name for nm,_ in extra): s["vertexCount"]=-1
    N=n+len(src); assert N<65536 or w==4; out=b""; at=0
    for k in sorted(st):
        at=(at+15)&~15; b=np.frombuffer(data[at:at+st[k]*n],np.uint8).reshape(n,st[k]); at+=st[k]*n; out+=b"\0"*(-len(out)%16)+b.tobytes()+b[src].tobytes()
    for s in d["m_SubMeshes"]:
        if s["vertexCount"]==-1: s["vertexCount"]=N-s["firstVertex"]
    vd["m_VertexCount"]=N; d["m_IndexBuffer"]=list(ix.tobytes()) if isinstance(d["m_IndexBuffer"],list) else ix.tobytes(); return out,{v:np.array(q[1:]) for q,v in new.items()}
BLOCK={10:8,12:16,25:16,26:8,27:16,24:16}
def tile_map(d,data,g):
    """the same blocks of a compressed map side by side, without loss"""
    f=d["m_TextureFormat"]; assert f in BLOCK,("map format",f); B=BLOCK[f]; w,h=d["m_Width"],d["m_Height"]; L=[]; o=0
    for m in range(d["m_MipCount"]): a,b=max(1,w>>m),max(1,h>>m); q=(max(1,(a+3)//4),max(1,(b+3)//4)); z=q[0]*q[1]*B; L.append((a,b,np.frombuffer(data[o:o+z],np.uint8).reshape(q[1],q[0],B))); o+=z
    good=[x for x in L if x[0]>=4 and x[1]>=4]; out=b""; n=0; W,H=w*g[0],h*g[1]
    while True:
        a,b=max(1,W>>n),max(1,H>>n); s=good[min(n,len(good)-1)][2]; q=(max(1,(a+3)//4),max(1,(b+3)//4)); out+=s[np.arange(q[1])%s.shape[0]][:,np.arange(q[0])%s.shape[1]].tobytes(); n+=1
        if (a==1 and b==1) or n>=d["m_MipCount"]+1: break
    d.update(m_Width=W,m_Height=H,m_MipCount=n); return out
def strip_bundle(d,key,objs,keep=False):
    """names and table of contents of our file"""
    c=d["m_Container"][0]; base=os.path.basename(key)[:-7]; d["m_Name"]=d["m_AssetBundleName"]=key
    if keep:                                                                                                         # CPC and Slick also list their material and maps one by one: only the prefab stays, and it loads everything
        q=[x for x in d["m_Container"] if x[0].endswith(".prefab")]; assert len(q)==1; d["m_Container"]=[(f"assets/dripordrown/{base}.prefab",q[0][1] if len(d["m_Container"])==1 else dict(q[0][1],preloadIndex=0,preloadSize=len(d["m_PreloadTable"])))]
    else: d["m_PreloadTable"]=[]; d["m_Container"]=[(f"assets/dripordrown/{base}_{n}.asset",dict(c[1],preloadIndex=0,preloadSize=0,asset={"m_FileID":0,"m_PathID":p})) for n,p in enumerate(objs)]
def store(d,z,data,new,w=None):
    """puts picture bytes into the .resS file"""
    data+=b"\0"*(-len(data)%16); d["image data"]=b""; d["m_CompleteImageSize"]=len(z); d["m_StreamData"].update(path=f"archive:/{new}/{new}.resS",offset=len(data),size=len(z)); return data+z
def tile_bundles(src,key,plan,folder,deps=()):
    """key: "dripordrown/<piece>/<piece>_tiles.bundle". One file per game file that tiled models or maps come from. Returns [(key, inner name of the game file or None)] and what was done"""
    import tiles,tempfile
    W=World(src,deps); colors,mats,maps,mesh=survey(W,list(plan),plan); ref={}; info=[]; made=[]
    for a in sorted(mesh,key=lambda p:(mesh[p][2],-W.get(p)[1]["m_VertexData"]["m_VertexCount"])):                              # finest first: the coarser ones follow it
        tex,skin,_=mesh[a]; o,d=W.get(a); b=W.T[a[0]][1]; v=raw(b,d) or bytes(d["m_VertexData"]["m_DataSize"]); q=tempfile.mkdtemp(); t=os.path.join(q,"m.obj"); open(t,"w",newline="\n").write(o.read().export())
        uv,keep,bad,extra=tiles.uv_all((t,tex),{k:p for k,p in plan.items() if k in tex},ref.get(skin)); os.remove(t); os.rmdir(q); ref.setdefault(skin,keep); new={}; [new.update(x) for x in uv.values()]; n=d["m_VertexData"]["m_VertexCount"]
        v,more=add_corners(d,v,tex,extra); new.update(more); v,was,now=set_uv(d,v,new); d["m_VertexData"]["m_DataSize"]=v; d["m_StreamData"].update(path="",offset=0,size=0); info.append((d["m_Name"],n,len(was)-n,len(new),bad[:3]))
    for n,c in enumerate(sorted({a[0] for a in list(mesh)+list(maps)},key=lambda c:c or "")):
        k=key if not n else key.replace("_tiles.",f"_tiles{n+1}."); new=cab(k); data=b""; e,b,old,f,trees=W.T[c]; mine=[p for q,p in mesh if q==c]; mp={p:g for (q,p),g in maps.items() if q==c}; f.externals.clear()
        for i,(o,d) in trees.items():
            if i in mine: o.save_typetree(d)
            elif i in mp: data=store(d,tile_map(d,raw(b,d) or bytes(d["image data"]),mp[i]),data,new); o.save_typetree(d)
            elif o.type.name=="AssetBundle": strip_bundle(d,k,mine+list(mp)); d["m_Dependencies"]=[]; o.save_typetree(d)
            else: del f.objects[i]
        save(b,f,old,new,data,folder+k); made.append((k,c))
    return made,info
def color_bundle(src,key,tex,folder,plan=None,tilekeys=(),deps=()):
    """tex: [(name of the color texture, our picture)]; tilekeys: from tile_bundles. Returns the keys of extra files: textures and materials that the game keeps outside the piece's own bundle"""
    plan=plan or {}; W=World(src,deps); names=[t for t,_ in tex]; colors,mats,maps,mesh=survey(W,names,plan); assert sorted(set(colors.values()))==list(range(len(names))),(names,colors)
    tk={c:k for k,c in tilekeys}; aux={}
    for c in sorted({a[0] for a in list(colors)+list(mats) if a[0]}): aux[c]=key.replace(".bundle",f"_part{len(aux)+1}.bundle")
    outer={a for a in list(colors)+list(mats) if a[0]}
    for c in [None]+list(aux):
        k=aux.get(c,key); new=cab(k); data=b""; e,b,old,f,trees=W.T[c]; mine={a[1] for a in list(colors)+list(mats) if a[0]==c}; X={}; uses=set()
        def ext(name):
            if name not in X: X[name]=external(f,name); uses.add(name.lower())
            return X[name]
        gone={i for i,(o,d) in trees.items() if (o.type.name!="AssetBundle" and i not in mine) and (c is not None or o.type.name in("Mesh","Texture2D"))}; todo=[]
        for i,(o,d) in trees.items():
            if i in gone: del f.objects[i]; continue
            if o.type.name=="AssetBundle" and c is not None: todo.append((o,d)); continue
            for q in refs(d):
                a=W.at(c,q)
                if a is None: continue
                if a in mesh or (a in maps and mats.get((c,i)) in plan): q["m_FileID"]=ext(cab(tk[a[0]])); continue
                if a in outer and a[0]!=c: q["m_FileID"]=ext(cab(aux[a[0]])); continue
                if a[0]==c and a[1] in gone: q["m_FileID"]=ext(old); continue
            if mats.get((c,i)) in plan:                                                                             # blood and dirt on top keep their size
                g=plan[mats[c,i]]["grid"]
                for z,v in d["m_SavedProperties"]["m_TexEnvs"]:
                    if z=="_DecalsTex": v["m_Scale"]["x"]*=g[0]; v["m_Scale"]["y"]*=g[1]
            if (c,i) in colors:
                q=colors[c,i]; img=Image.open(tex[q][1]).convert("RGBA"); z,n,fmt=mips(img); data=store(d,z,data,new); d.update(m_Name=os.path.basename(key)[:-7]+("_d" if len(names)==1 else f"_{q+1}_d"),m_Width=img.width,m_Height=img.height,m_MipCount=n,m_TextureFormat=int(fmt))
            todo.append((o,d))
        for o,d in todo:
            if o.type.name=="AssetBundle":
                if c is None: assert d["m_AssetBundleName"] in src.replace("\\","/")
                strip_bundle(d,k,sorted(mine),c is None); d["m_Dependencies"]=list(d["m_Dependencies"])+sorted(uses-set(d["m_Dependencies"]))
            o.save_typetree(d)
        save(b,f,old,new,data,folder+k)
    return list(aux.values())
