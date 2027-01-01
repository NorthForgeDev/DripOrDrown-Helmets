"""Everything from the game's gear to finished textures, one piece after the other.   textures.py [<piece> ...]   (nothing = all pieces; takes hours)"""
import sys,os,json,subprocess,uses,piece
from paths import ROOT,PIECES
P=json.load(open(PIECES+"pieces.json",encoding="utf8")); T=ROOT+"tools/"; run=lambda *a:subprocess.run([sys.executable,"-X","utf8",T+a[0],*a[1:]],check=True)
for k in P:
    if k in sys.argv[1:] or P[k].get("only_stencil"): uses.read(k); piece.extras(k)
for k in sys.argv[1:] or [k for k,p in P.items() if not p.get("only_stencil")]: uses.read(k); piece.extras(k); run("build.py",k,"nosheet"); run("tiles.py",k,"paint","all","all"); run("finish.py",k)
