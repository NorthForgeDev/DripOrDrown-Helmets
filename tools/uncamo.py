"""Takes an old print with big shapes (M81, MultiCam) out of the brightness of the cloth. Used by bag.py when old_camo has edges=True.
Idea: light does not jump where the old color changes. The real brightness of each old color is measured from the jumps at all its borders and divided out; the borders themselves are filled from both sides."""
import numpy as np
def by_edges(s,w,bl,wbl):
    O=s.M["old_camo"]; C0=np.array(O["colors"],np.float32)/255; W=np.array([.3,.59,.11],np.float32); n=len(C0); turns=O.get("turns",6); S=O.get("step",4); own=s.own
    a=np.stack([wbl(s.rgb[...,i],w+1e-4,O.get("blur",1.5)) for i in range(3)],-1); lum=s.rgb@W; l=a@W; ok=(w>.5)&(l>.015); lk=np.log(C0@W); ll=np.log(np.maximum(l,.01))
    ch=a/np.maximum(a.sum(-1),.02)[...,None]; C1=C0/C0.sum(1,keepdims=True); I=np.exp(wbl(ll,ok*1.,O.get("start",45))-lk.mean())
    for it in range(turns):
        mid=np.median(I[ok][::7]); f=ll-np.log(np.clip(I,mid*.12,mid*O.get("cap",1.3)))             # cap: a bright worn spot must not run away
        D=np.stack([bl(((ch-C1[i])**2).sum(-1)*O.get("hue",900)+(f-lk[i])**2*O.get("light",1.2),O.get("smooth",1.5)) for i in range(n)],-1); lab=D.argmin(-1)
        # median jump of log brightness between each pair of colors, S texels to either side of the border
        J=np.zeros((n,n)); Z=np.zeros((n,n))
        for ax in(0,1):
            r=lambda q,v:np.roll(q,v,ax)
            A,B=r(lab,S),r(lab,-S); g=(A!=B)&ok&r(ok,S)&r(ok,-S)&(r(own,S)==r(own,-S))&(r(lab,2*S)==A)&(r(lab,-2*S)==B); d=(r(ll,S)-r(ll,-S))[g]; A=A[g]; B=B[g]
            for i in range(n):
                for j in range(n):
                    m=(A==i)&(B==j)
                    if i!=j and m.sum()>80: q=np.median(d[m])*m.sum(); J[i,j]+=q; J[j,i]-=q; Z[i,j]+=m.sum(); Z[j,i]+=m.sum()
        if Z.sum(): L=np.diag(Z.sum(1))-Z; new=np.linalg.lstsq(np.vstack([L,np.ones(n)*Z.max()]),np.r_[J.sum(1),lk.sum()*Z.max()],rcond=None)[0]; lk=.3*lk+.7*new
        if "fixed" in O: lk=np.log(C0@W)                                                         # trust the colors of the config instead of the jumps
        edge=np.zeros_like(ok)
        for ax in(0,1):
            for v in(-1,1): edge|=np.roll(lab,v,ax)!=lab
        inner=ok*np.clip(1-bl(edge*1.,O.get("gap",1.6))*3.5,0,1); R0=np.exp(ll-lk[lab]); r=(30,20,14,10,8,6)[min(it,5)] if it<turns-1 else O.get("radius",5)
        far=wbl(R0,inner+1e-4*ok,r*3); t=np.clip(bl(inner,r)*6,0,1); I=wbl(R0,inner+1e-5*ok,r)*t+far*(1-t)
        for i in range(n):                                                                       # colors as they really are on this bag
            m=(lab==i)&(inner>.9)
            if O.get("gather",True) and m.sum()>999: C1[i]=.5*C1[i]+.5*np.median(ch[m][::5],0)
    print("old colors, brightness",np.exp(lk).round(3).tolist(),"share",(np.bincount(lab[ok],minlength=n)/ok.sum()).round(2).tolist()); s.lab=lab
    fine=np.clip(lum/np.maximum(np.exp(lk)[lab]*I,.01),.4,1.6)*inner+(1-inner); mid=np.median(I[ok][::7]); I=np.maximum(I,mid*.02); q=np.minimum(I/mid,1.+.35*np.tanh((I/mid-1)/.35)); I=q**O.get("keep",1.)          # keep below 1: weaker light, for stains of the print that are left (folds then come from the normal map: relief)
    return I*fine**O.get("fine",.4)*s.relief(O.get("relief",.5))
