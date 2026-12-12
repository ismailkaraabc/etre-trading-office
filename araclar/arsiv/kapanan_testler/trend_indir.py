"""5 Kas: HL 1 sa mum (ilk 40 coin, ~208 gün) + funding (ilk 20) indirir; canlı botun kotasına dokunmamak için yavaş."""
import httpx,json,sys,time,pickle
SP=sys.argv[1]; U='https://api.hyperliquid.xyz/info'
cl=httpx.Client(timeout=30)
def p(b):
    for i in range(6):
        r=cl.post(U,json=b)
        if r.status_code==200: return r.json()
        time.sleep(15*(i+1))
    raise SystemExit('hata '+str(r.status_code))
m=p({'type':'metaAndAssetCtxs'})
un=m[0]['universe'];cx=m[1]
v=sorted([(float(c.get('dayNtlVlm') or 0),u['name']) for u,c in zip(un,cx) if not u.get('isDelisted')],reverse=True)
coins=[n for _,n in v[:40]]; print(coins,flush=True)
now=int(time.time()*1000); bas=now-3600_000*4990
C={}
for c in coins:
    d=p({'type':'candleSnapshot','req':{'coin':c,'interval':'1h','startTime':bas,'endTime':now}})
    C[c]=[(x['t'],float(x['o']),float(x['h']),float(x['l']),float(x['c']),float(x['v'])) for x in d]
    time.sleep(4); print(c,len(C[c]),flush=True)
pickle.dump(C,open(SP+'/hl_1h.pkl','wb'))
F={}
for c in coins[:20]:
    t=bas;L=[]
    while t<now:
        d=p({'type':'fundingHistory','coin':c,'startTime':t})
        if not d: break
        L+=[(x['time'],float(x['fundingRate'])) for x in d]
        t=d[-1]['time']+1
        time.sleep(4)
        if len(d)<400: break
    F[c]=L;print('f',c,len(L),flush=True)
    pickle.dump(F,open(SP+'/hl_fnd.pkl','wb'))
print('BITTI')
