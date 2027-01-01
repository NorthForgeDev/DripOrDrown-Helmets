"""All looks of a piece and its sheets.   build.py <key> [nosheet|sheets] [n=1,3] [looks ...]
Textures are made in 3 processes, sheets two at a time. Sheets: <work>/textures/<key>_sheet1.png (the original and the first 3 looks), _sheet2 ... (4 each), _worn.png (worn model in two looks).
nosheet: only the textures. sheets: only the sheets (looks given: only the sheets these are on)."""
import sys,subprocess,time
from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode=True; 
import piece,os; HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/')+'/'
key,*a=sys.argv[1:]; C=piece.config(key); n=next((x[2:].split(",") for x in a if x.startswith("n=")),None) or [str(i) for i in piece.todo(C)]; looks=[x for x in a if x in piece.LABEL]; every=C["colors"]
def run(x): t=time.time(); q=subprocess.run([sys.executable,"-X","utf8",HERE+x[0],key]+x[1:],capture_output=True,text=True); return f"[{time.time()-t:.0f} s] {' '.join(x)[:90]}\n"+(q.stdout if x[0]!="sheet.py" else "")+q.stderr[-900:]
def sheets():
    """[(name, looks)], also used by finish.py"""
    l=["original"]+every; s=[(f"sheet{i//4+1}",l[i:i+4]) for i in range(0,len(l),4)]; p=[c for c in("woodland","coyote","multicam","black") if c in every][:2]; return s+[("worn",p)]
if __name__=="__main__":
    with ThreadPoolExecutor(3) as e:
        if "sheets" not in a:
            j=[["piece.py","make",i,",".join(looks or every)] for i in n]
            if len(j)==1: c=looks or every; j=[["piece.py","make",n[0],",".join(c[i::3])] for i in range(3) if c[i::3]]
            print(*e.map(run,j))
    with ThreadPoolExecutor(2) as e:
        if "nosheet" not in a: print(*e.map(run,[["sheet.py",s]+l for s,l in sheets() if not looks or set(l)&set(looks)]))
