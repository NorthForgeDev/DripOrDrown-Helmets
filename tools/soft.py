"""Takes an old print with soft edges (MultiCam, A-TACS) out of the brightness. Used by bag.py when old_camo has soft=<radius>.
The colors cannot be told apart, so the light is only taken at a scale bigger than the shapes of the print; what is darker than any color of the print can be (below "dark" times its surroundings) is a real crease or seam; small folds and weave come from the normal map."""
import numpy as np
def light(s,w,bl,wbl):
    O=s.M["old_camo"]; lum=s.rgb@np.array([.3,.59,.11],np.float32); ok=(w>.5)&(lum>.01); q=np.zeros_like(lum)
    lo=np.maximum(wbl(lum,ok*w+1e-5,O["soft"]),.004); mid=np.median(lo[ok][::7]); I=(np.clip(lo/mid,.03,1.5))**O.get("keep",.55)
    crease=np.clip(bl(lum,.8)/(lo*O.get("dark",.42)),.3,1); return I*crease*s.relief(O.get("relief",.9))
