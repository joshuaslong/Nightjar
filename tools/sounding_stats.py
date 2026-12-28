"""Monthly wind, freezing level and tropopause height from one station of NOAA's Integrated
Global Radiosonde Archive (IGRA), for the weather figures in the N-002 notes.

Download and unzip a station file, for Tucson
https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-por/USM00072274-data.txt.zip
then: python tools/sounding_stats.py USM00072274-data.txt 1996
"""
import sys, numpy as np, collections
f=open(sys.argv[1]); y0=int(sys.argv[2])
W=collections.defaultdict(list)  # (month, plev)->speeds
Z=collections.defaultdict(list)
FZ=collections.defaultdict(list); CP=collections.defaultdict(list)
keep=False; lev=[]; mon=None
def flush():
    if not keep or not lev: return
    # lev: (p,z,t,ws)
    for p,z,t,ws in lev:
        if p in (85000,70000,50000,40000,30000,20000):
            if ws>=0: W[(mon,p)].append(ws/10)
            if z>-8000: Z[(mon,p)].append(z)
    zt=sorted([(z,t) for p,z,t,ws in lev if z>-8000 and t>-8000])
    for (z1,t1),(z2,t2) in zip(zt,zt[1:]):
        if t1>0>=t2 and z2>z1:
            FZ[mon].append(z1+(z2-z1)*(t1-0)/(t1-t2)); break
    zz=[(t,z) for z,t in zt if 8000<z<20000]
    if len(zz)>5: CP[mon].append(min(zz)[1])
for line in f:
    if line[0]=='#':
        flush(); lev=[]
        y=int(line[13:17]); mon=int(line[18:20]); keep=y>=y0
        continue
    if not keep: continue
    try:
        p=int(line[9:15]); z=int(line[16:21]); t=int(line[22:27]); ws=int(line[46:51])
    except ValueError: continue
    lev.append((p,z,t/10 if t>-8000 else -9999,ws))
flush()
print("scalar wind speed m/s: median / 90th pct ; mean height m")
for p in (85000,70000,50000,40000,30000,20000):
    print(p//100,"hPa")
    for m in range(1,13):
        a=np.array(W[(m,p)]); z=np.mean(Z[(m,p)]) if Z[(m,p)] else float('nan')
        print(f"  {m:2d} n={len(a):5d} med {np.median(a):5.1f} p90 {np.percentile(a,90):5.1f} mean {a.mean():5.1f}  z {z:6.0f}")
print("freezing level m MSL: p10 / median / p90 ; cold point height median")
for m in range(1,13):
    a=np.array(FZ[m]); c=np.array(CP[m])
    print(f"  {m:2d} {np.percentile(a,10):6.0f} {np.median(a):6.0f} {np.percentile(a,90):6.0f}   cp {np.median(c):6.0f} p90 {np.percentile(c,90):6.0f}")
