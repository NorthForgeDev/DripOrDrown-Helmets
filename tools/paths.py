"""Where things are. Copy local.example.json to local.json and put your own folders in it."""
import json,os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\","/")+"/"
_f=ROOT+"local.json"
if not os.path.exists(_f): raise SystemExit("local.json is missing: copy local.example.json to local.json and fill in your folders")
_c=json.load(open(_f,encoding="utf8")); _d=lambda k:_c[k].replace("\\","/").rstrip("/")+"/"
SPT=_d("spt")                                                    # the SPT installation; only read, never changed
WORK=_d("work")                                                  # everything that is made: exports of the game's gear, textures, the finished mod
WINDOWS=SPT+"EscapeFromTarkov_Data/StreamingAssets/Windows/"; DATABASE=SPT+"SPT_Runtime/SPT_Data/database/"
PIECES,PATTERNS=ROOT+"pieces/",ROOT+"patterns/"; OUT=WORK+"textures/"
MOD=WORK+"pkg/SPT_Runtime/user/mods/DripOrDrownHelmets/"; DLL=WORK+"bin/DripOrDrownHelmets.dll"; BLENDER=_c.get("blender","blender")
for d in(WORK+"source/pieces",WORK+"source/tiles",WORK+"done",OUT): os.makedirs(d,exist_ok=True)
def render(*a):
    import subprocess; return subprocess.run([BLENDER,"-b","--factory-startup","-P",ROOT+"tools/render_item.py","--",*map(str,a)],capture_output=True,text=True)
