
import datetime as dt, tempfile, os, numpy as np
from clima import alta_pressao as A, bacias as B
from ecmwf.opendata import Client
m=B.Mascaras(B.carregar_poligonos('.'))
r={}
for n,ds in (("R2","ncep.reanalysis2.dailyavgs"),("R1","ncep.reanalysis.dailyavgs")):
    try: r[n]=A.reanalise(2026,ds); print(n,"ate",max(r[n]))
    except Exception as e: print(n,e); r[n]={}
for n in r:
    v=[z for d,z in r[n].items() if d.month in(11,12)]; print(n,"nov-dez 2026 media",np.mean(v) if v else None)
# analise ECMWF (passo 0, 00Z e 12Z) x reanalise, nos ultimos dias comuns
fim={n:max(x) for n,x in r.items() if x}
dias=sorted({f-dt.timedelta(days=k) for f in fim.values() for k in range(0,12)})
for d in dias:
    z=[]
    for h in (0,12):
        f=tempfile.mktemp()
        try:
            Client(source="aws",model="ifs",resol="0p25").retrieve(date=int(d.strftime("%Y%m%d")),time=h,type="fc",levtype="pl",levelist=500,param="gh",step=0,target=f)
            z.append(A._ler(f,m)[0]["z"][0])
        except Exception as e: print(d,h,str(e)[:100])
    if z: print(d,"ECMWF",round(np.mean(z)),{n:round(x[d]) if d in x else None for n,x in r.items()})
