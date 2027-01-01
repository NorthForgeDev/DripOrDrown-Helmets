"""Builds the mod from the painted textures:   build_mod.py [only=<key,key>] [all]     -> <work>/pkg
Files newer than their pictures stay, "all" makes every one again. Single colors are stored at the size of the original texture, camo looks at twice that.
Item IDs come from "<piece>:<look>". Never change a key once a character owns the item."""
import sys,os,glob,json,hashlib,shutil,tempfile
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
import gearbundle as G,tiles,piece
from paths import WINDOWS as E,DATABASE as DB,WORK,MOD as OUT,DLL,PIECES,ROOT
load=lambda p:json.load(open(p,encoding="utf8")); mid=lambda key:hashlib.md5(("DripOrDrown:"+key).encode()).hexdigest()[:24]
def small(f,w):
    im=Image.open(f).convert("RGBA")
    if im.width<=w: return f
    t=os.path.join(tempfile.mkdtemp(),"t.png"); Image.merge("RGBA",[c.resize((w,w),Image.BOX) for c in im.split()]).save(t,compress_level=1); return t
def one(a):
    """all files of one piece"""
    key,clone,path,deps,OUT,every=a; done=load(WORK+f"done/{key}.json"); src=E+path; B=OUT+"bundles/"; names=list(done["textures"]); pf=WORK+f"source/tiles/{key}.json"; plan=load(pf) if os.path.exists(pf) else {}; plan={n:p for n,p in plan.items() if n in names}; man=[]; made=[]; log=[]
    camos=[c for c in done["colors"] if c in tiles.CAMOS]; tk=f"dripordrown/{key}/{key}_tiles.bundle"
    if plan and camos:
        made,info=G.tile_bundles(src,tk,plan,B,[E+d for d in deps]); log.append(str(info))
        for k,_ in made: man.append(dict(key=k,dependencyKeys=[]))
    import UnityPy; wide={o.read().m_Name:o.read().m_Width for s in [src]+[E+d for d in deps if os.path.basename(d) not in("shaders","cubemaps")] for o in UnityPy.load(s).objects if o.type.name=="Texture2D"}
    for c in done["colors"]:
        k=f"dripordrown/{key}/{key}_{c}.bundle"; dst=B+k; tl=bool(plan) and c in camos; fs=[(n,piece.OUT+(done["textures"][n].format(color=c).replace(".png","_tiles.png") if tl and n in plan else done["textures"][n].format(color=c))) for n in names]
        if every or not os.path.exists(dst) or os.path.getmtime(dst)<max(os.path.getmtime(f) for _,f in fs): G.color_bundle(src,k,[(n,f if c in camos else small(f,wide[n])) for n,f in fs],B,plan if tl else None,made if tl else (),[E+d for d in deps])
        aux=sorted("dripordrown/%s/%s"%(key,os.path.basename(x)) for x in glob.glob(dst.replace(".bundle","_part*.bundle"))); more=[m for m,_ in made] if tl else []
        for a in aux: man.append(dict(key=a,dependencyKeys=deps+more))
        man.append(dict(key=k,dependencyKeys=deps+[path]+more+aux)); log.append(f"{k} {os.path.getsize(dst)//1024} KB")
    return key,man,log
if __name__=="__main__":
    A={k:p for k,p in load(PIECES+"pieces.json").items() if not p.get("only_stencil")}; only=next((x[5:].split(",") for x in sys.argv if x.startswith("only=")),None); I,L,W=load(DB+"templates/items.json"),load(DB+"locales/global/en.json"),load(E+"Windows.json"); every="all" in sys.argv
    if every: shutil.rmtree(WORK+"pkg",ignore_errors=True)
    jobs=[]
    for k,p in A.items():
        if only and k not in only: continue
        f=I[p["clone"]]["_props"]["Prefab"]["path"]; assert f==p["bundle"] and p["cut"] in L[p["clone"]+" Name"]; jobs.append((k,p["clone"],f,W[f]["Dependencies"],OUT,every))
    man=[]; gear=[]
    with ProcessPoolExecutor(4) as ex:
        for (k,m,log),j in zip(ex.map(one,jobs),jobs):
            man+=m; print(k,len(m),"files",flush=True)
            for c in load(WORK+f"done/{k}.json")["colors"]: gear.append(dict(Id=mid(f"{k}:{c}"),Original=j[1],Cut=A[k]["cut"],Put=A[k]["put"].format(piece.LABEL[c]),Label=piece.LABEL[c],Bundle=f"dripordrown/{k}/{k}_{c}.bundle"))
    assert all(os.path.exists(OUT+"bundles/"+m["key"]) for m in man); os.makedirs(OUT+"db",exist_ok=True); json.dump(gear,open(OUT+"db/gear.json","w",encoding="utf8"),indent=2); json.dump({"manifest":man},open(OUT+"bundles.json","w",encoding="utf8"),indent=2)
    shutil.copy2(DLL,OUT); shutil.copy2(ROOT+"LICENSE",OUT+"LICENSE.txt"); print(len(gear),"versions in",OUT)
