import sqlite3,json,time,statistics as st,sys
c=sqlite3.connect('file:veri/etre2.db?mode=ro',uri=True); c.row_factory=sqlite3.Row
bas=c.execute("SELECT MIN(ts) FROM kasa_hareket WHERE mod='gercek' AND taraf='kaldirac'").fetchone()[0]
rs=[dict(r) for r in c.execute("SELECT * FROM pozisyon INDEXED BY ix_poz_acik_acilis WHERE taraf='kaldirac' AND defter='ana' AND durum='kapali' AND acilis_ts>=? AND gercek=1",(bas-60,)) if (r['trader_id'] or 0)>0 and (r['cikis_neden'] or '')!='elle' and r['pnl'] is not None]
for r in rs:
    r['dj']=json.loads(r['durum_json'] or '{}')
    k=(r['giris_fiyat']-r['trader_fiyat'])/r['trader_fiyat'] if r['trader_fiyat'] and r['giris_fiyat'] else None
    r['kov']=None if k is None else (k if r['yon']=='long' else -k)
def oz(ad,xs):
    if not xs: print(f"  {ad:<46} n  0"); return
    kv=[x['kov'] for x in xs if x['kov'] is not None]
    print(f"  {ad:<46} n{len(xs):>3} net {sum(x['pnl'] for x in xs):+7.2f} $ ort {100*st.fmean(x['sonuc_pct'] for x in xs):+6.2f}% kazanan %{100*sum(x['pnl']>0 for x in xs)/len(xs):3.0f} | kovalama ort {100*st.fmean(kv) if kv else 0:+.3f}% medyan {100*st.median(kv) if kv else 0:+.3f}%")
mk=[r for r in rs if 'giris_maker' in r['dj']]
print("maker girişli ilk işlem:", time.strftime('%d %b %H:%M',time.localtime(min(r['acilis_ts'] for r in mk))) if mk else '-')
oz("maker öncesi (yalnız IOC)",[r for r in rs if 'giris_maker' not in r['dj']])
oz("maker dönemi: tümü",mk)
oz("  tamamı maker doldu",[r for r in mk if r['dj']['giris_maker']>=0.99])
oz("  maker dolmadı -> IOC",[r for r in mk if r['dj']['giris_maker']<=0.01])
oz("  kısmi",[r for r in mk if 0.01<r['dj']['giris_maker']<0.99])
print("  IOC'ye düşme notları:",{n:sum(1 for r in mk if r['dj'].get('giris_maker_not')==n) for n in {r['dj'].get('giris_maker_not') for r in mk}})
# maker kazancı: o an IOC fiyatına göre
kz=[]
for r in mk:
    p0=r['dj'].get('giris_ioc_px0')
    if p0 and r['giris_fiyat']:
        d=(p0-r['giris_fiyat'])/p0*(1 if r['yon']=='long' else -1)
        kz.append((d,r))
if kz:
    print(f"  o anki IOC fiyatına göre giriş kazancı: n{len(kz)} ort {100*st.fmean(d for d,_ in kz):+.3f}% (notional), toplam {sum(d*r['notional'] for d,r in kz):+.3f} $")
    for ad,f in (("maker doldu",lambda r:r['dj']['giris_maker']>=0.99),("IOC'ye düştü",lambda r:r['dj']['giris_maker']<=0.01)):
        x=[(d,r) for d,r in kz if f(r)]
        if x: print(f"     {ad:<14} n{len(x)} ort {100*st.fmean(d for d,_ in x):+.3f}% toplam {sum(d*r['notional'] for d,r in x):+.3f} $ | bekleme ort {st.fmean((r['dj'].get('giris_maker_sn') or 0) for _,r in x):.1f} sn")
# giriş sonrası ilk hareket: zirve/dip yok mu? fiyat getirisi (kaldıraçsız) ve kovalama ilişkisi
print("\nkovalama ile sonuç (fiyat getirisi = sonuç/kaldıraç), GERÇEK:")
def kor(xs,ys):
    n=len(xs); mx,my=st.fmean(xs),st.fmean(ys)
    sx=sum((x-mx)**2 for x in xs)**.5; sy=sum((y-my)**2 for y in ys)**.5
    return sum((x-mx)*(y-my) for x,y in zip(xs,ys))/(sx*sy) if sx and sy else 0
g=[(r['kov'],r['sonuc_pct']/(r['kaldirac'] or 1)) for r in rs if r['kov'] is not None]
print(f"  n{len(g)} korelasyon {kor([a for a,_ in g],[b for _,b in g]):+.3f}")
# GÖLGE: lab defteri
print("\nGÖLGE (lab defteri, kapalı, trader_fiyat ve giris_fiyat dolu):")
lab=[dict(r) for r in c.execute("SELECT yon,giris_fiyat,trader_fiyat,sonuc_pct,kaldirac,acilis_ts,gecikme_sn,trader_id,varlik FROM pozisyon INDEXED BY ix_poz_acik_acilis WHERE taraf='kaldirac' AND defter='lab' AND durum='kapali' AND acilis_ts>=?",(bas,)) if r['giris_fiyat'] and r['trader_fiyat'] and r['sonuc_pct'] is not None]
for r in lab:
    k=(r['giris_fiyat']-r['trader_fiyat'])/r['trader_fiyat']; r['kov']=k if r['yon']=='long' else -k; r['g']=r['sonuc_pct']/(r['kaldirac'] or 1)
lab=[r for r in lab if abs(r['kov'])<0.2 and abs(r['g'])<2]
print(f"  n{len(lab)} korelasyon(kovalama, fiyat getirisi) {kor([r['kov'] for r in lab],[r['g'] for r in lab]):+.3f}")
for lo,hi in ((-1,-0.005),(-0.005,-0.001),(-0.001,-0.0002),(-0.0002,0.0002),(0.0002,0.001),(0.001,0.005),(0.005,0.015),(0.015,1)):
    x=[r for r in lab if lo<=r['kov']<hi]
    if x:
        gs=[r['g'] for r in x]; se=st.stdev(gs)/len(gs)**.5 if len(gs)>1 else 0
        print(f"   kovalama {100*lo:>+7.2f}% .. {100*hi:<+7.2f}% n{len(x):>5} fiyat getirisi ort {100*st.fmean(gs):+.3f}% (±{100*1.96*se:.3f}) medyan {100*st.median(gs):+.3f}% kazanan %{100*sum(v>0 for v in gs)/len(gs):.0f} | trader sayısı {len({r['trader_id'] for r in x})}")
print("\nGÖLGE gecikmeye göre:")
lab2=[r for r in lab if r['gecikme_sn'] is not None]
for lo,hi in ((0,1),(1,2),(2,5),(5,15),(15,60),(60,1e9)):
    x=[r for r in lab2 if lo<=r['gecikme_sn']<hi]
    if len(x)>1:
        gs=[r['g'] for r in x]; se=st.stdev(gs)/len(gs)**.5
        print(f"   {lo:>3} .. {hi:<6g} sn n{len(x):>5} fiyat getirisi ort {100*st.fmean(gs):+.3f}% (±{100*1.96*se:.3f}) | kovalama ort {100*st.fmean(r['kov'] for r in x):+.3f}%")
# maker dönemi ücret tasarrufu
uc=sum(r['notional']*0.0003 for r in mk if r['dj']['giris_maker']>=0.99)
print(f"\nmaker dolan {sum(1 for r in mk if r['dj']['giris_maker']>=0.99)} işlemde ücret tasarrufu ≈ {uc:.3f} $ ; işlem başı sonuç oynaklığı (std pnl) {st.stdev(r['pnl'] for r in rs):.2f} $")
