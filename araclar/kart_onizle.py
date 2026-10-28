import time, random
from etre2.gorsel import kart as _K
ciz_kart = lambda *a, **k: _K.ciz_kart(*a, **k)
now=time.time(); r=random.Random(3)
def seri(b): 
    v=b; out=[]
    for i in range(300):
        v*=1+r.gauss(0.0008,0.01); out.append([now-7*86400+i*2016, v])
    return out
def kasa(t, u, sol, pc): return {"toplam_usd":u,"toplam":sol,"kar_zarar_pct":pc,"mod":"sim"}
sp={"taraf":"spot","mod":"sim","kasa":kasa("spot",231.4,2.214,0.106),"sol_usd":104.5,"seri":seri(209),
 "acik":[{"sembol":s,"trader":t,"yas":r.randint(60,30000),"sonuc":r.uniform(-0.3,0.9),"deger_usd":r.uniform(3,15),"ana_para":r.random()<0.3,"deneme":r.random()<0.2} for s,t in [("BONK2","Cented"),("PEPEGPT","fauni"),("WIF420","bystevenr"),("MOODENG","glabuz"),("CHILLGUY","jakeyPRMR")]],
 "kapali":[{"sembol":s,"trader":t,"sonuc":x,"pnl_usd":x*5.4,"neden":n,"sure":r.randint(300,20000)} for s,t,x,n in [("GOAT","fauni",0.62,"ana para alındı"),("ZEREBRO","Cented",-0.37,"stop"),("FARTCOIN","glabuz",0.08,"trader sattı"),("AI16Z","bystevenr",-0.11,"süreli stop"),("POPCAT","jakeyPRMR",1.4,"3x kâr satışı")]],
 "bugun":{"acilan":23,"n":19,"pnl":0.031},"oda":{"n":17,"deneme":0,"aday":32,"max":20},"durdur":False}
kl={"taraf":"kaldirac","mod":"sim","kasa":kasa("k",214.9,2.056,0.028),"sol_usd":104.5,"seri":seri(209),
 "acik":[{"sembol":c,"yon":y,"kaldirac":l,"trader":t,"yas":r.randint(600,90000),"sonuc":r.uniform(-0.4,0.6),"teminat":5.4,"upnl":r.uniform(-2,3)} for c,y,l,t in [("BTC","long",5,"0x3cc5…8d2"),("ETH","short",3,"Brussa"),("HYPE","long",4,"moisy")]],
 "kapali":[{"sembol":c,"trader":t,"sonuc":x,"pnl_usd":x*5.4,"neden":n,"sure":r.randint(3000,90000),"yon":y} for c,y,t,x,n in [("SOL","long","Brussa",0.33,"trader kapattı"),("BTC","short","0x39a2…da3",-0.21,"süreli stop"),("XRP","long","moisy",0.12,"zirveden düşüş")]],
 "bugun":{"acilan":6,"n":4,"pnl":3.1},"oda":{"n":11,"deneme":2,"aday":44,"max":20},"durdur":False}
open("veri/onizleme/kart.png","wb").write(ciz_kart({"ts":now,"sol_usd":104.5,"spot":sp,"kaldirac":kl}))
