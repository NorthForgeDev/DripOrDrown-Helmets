"""Checks a finished piece and writes <work>/done/<key>.json.   finish.py <key>   finish.py <key> check   (only checks)"""
import sys,json,os,numpy as np
sys.dont_write_bytecode=True; 
from PIL import Image
import piece,geo,uses,UnityPy
key=sys.argv[1]; say=sys.argv[2] if len(sys.argv)>2 else ""; C=piece.config(key); u=geo.info(key); P=uses.pieces()[key]; bad=[]
env=UnityPy.load(uses.E+P["bundle"]); names=[o.read().m_Name for o in env.objects if o.type.name=="Texture2D"]+[t for t,x in u["textures"].items() if x.get("outside")]                                            # fresh from the game, not from the export
d,w=geo.models(u,C); every={t for r in u["renderers"] for m in r["materials"] for t in [(u["materials"].get(m,{"tex":{}})["tex"].get("_MainTex") or [None])[0]]}
for t in C["all"]:
    if names.count(t)!=1: bad.append(f"{t}: {names.count(t)} times in the bundle")
    if t not in d[1]: bad.append(f"{t}: not on the dropped model")
    if w and t not in w[1]: bad.append(f"{t}: not on the worn model")
for t in every-set(C["all"])-{None}: bad.append(f"{t}: used by a model, but not in the list")
for t in C["textures"]:
    if t not in C["all"]: bad.append(f"{t}: in the config, but not in the list")
mid={}
for n in piece.todo(C):
    t=C["all"][n-1]; o=Image.open(piece.R+f"source/pieces/{key}/{t.replace('/','_')}.png").convert("RGBA"); N=min(2048,2*o.width); al=o.getchannel("A"); al=np.array(al.resize((N,N),Image.LANCZOS) if o.width!=N else al)
    if t not in C["textures"]: bad.append(f"{t}: nothing in the config")
    for c in C["colors"]:
        f=piece.OUT+piece.draft(C,key,c,n)
        if not os.path.exists(f): bad.append("missing "+f); continue
        im=Image.open(f)
        if im.size!=(N,N) or im.mode!="RGBA" or not (np.array(im.getchannel("A"))==al).all(): bad.append(f"size, mode or alpha wrong: {f}")
        if os.path.getmtime(f)<os.path.getmtime(piece.PIECES+f"{key}.py"): mid.setdefault("older than the config",[]).append(os.path.basename(f))
if missing:=[c for c in P["make"] if c not in C["colors"]]: bad.append(f"looks not made: {missing}")
for k,v in mid.items(): print("note,",k,":",len(v),"pictures, for example",v[0])
print(f"{key}: {len(piece.todo(C))} textures x {len(C['colors'])} looks,",("NOT OK\n  "+"\n  ".join(bad)) if bad else "all checks ok")
if bad: sys.exit(1)
if say!="check":
    J=dict(clone=C["clone"],textures={C["all"][n-1]:piece.draft(C,key,"{color}",n) for n in piece.todo(C)},untouched=C["untouched"],colors=C["colors"],angle=C["angle"],obj=os.path.basename(d[0])[:-4]); f=piece.R+f"done/{key}.json"; open(f+".tmp","w",encoding="utf8",newline="\n").write(json.dumps(J,indent=1)+"\n"); os.replace(f+".tmp",f)
    print("written",f)
