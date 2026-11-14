"""5 Kas: HL trend geriye testi. Kullanım: python araclar/trend_indir.py KLASOR, sonra python araclar/trend_geriye.py KLASOR (1 sa mum + funding)."""
import pickle,sys,numpy as np,datetime as dt
sys.stdout.reconfigure(encoding='utf-8')
SP=sys.argv[1]
C=pickle.load(open(SP+'/hl_1h.pkl','rb'));F=pickle.load(open(SP+'/hl_fnd.pkl','rb'))
print('fnd',{k:len(v) for k,v in F.items()})
coins=['BTC','ETH','SOL','HYPE']
ts=sorted(set(t for c in coins for t,*_ in C[c]));idx={t:i for i,t in enumerate(ts)}
P=np.full((len(ts),4),np.nan);FN=np.zeros_like(P)
for j,c in enumerate(coins):
    for t,o,h,l,cl,v in C[c]:P[idx[t],j]=cl
    for t,f in F.get(c,[]):
        k=idx.get(t//3600000*3600000)
        if k is not None:FN[k,j]=f
for i in range(1,len(P)):
    m=np.isnan(P[i]);P[i,m]=P[i-1,m]
print('ort fnd/yil %',(FN.mean(0)*24*365*100).round(1))
FEE=0.00055
def sg(i,L,mode):
    m=np.array([np.sign(P[i]/P[i-l*24]-1) for l in L])
    return {'ort':m.mean(0),'cogun':np.sign(m.sum(0))}[mode]
def bt(L,mode,ofs=0,H=24,kal=1.0):
    w=np.zeros(4);R=[];TT=[]
    for i in range(24*31+ofs,len(P)-H,H):
        nw=sg(i,L,mode)/4*kal
        r=P[i+H]/P[i]-1;fee=np.abs(nw-w).sum()*FEE;fn=(FN[i:i+H].sum(0)*nw).sum()
        R.append((nw*r).sum()-fee-fn);w=nw*(1+r)/(1+(nw*r).sum());TT.append(ts[i])
    return np.array(R),TT
def rap(R,ad):
    s=lambda x:x.mean()/x.std()*365**.5 if x.std()>0 else 0
    n=len(R);eq=np.cumprod(1+R);dd=(eq/np.maximum.accumulate(eq)-1).min()
    print(f"{ad:30s} {eq[-1]-1:+7.1%} n{n} Sh{s(R):+.2f} parca {s(R[:n//3]):+.2f} {s(R[n//3:2*n//3]):+.2f} {s(R[2*n//3:]):+.2f} DD{dd:.1%}")
E7=(7,14,30)
for L,ad in [((7,),'7g'),((14,),'14g'),((30,),'30g'),(E7,'7/14/30'),((3,7,14,30),'3/7/14/30')]:
    for mo in ('cogun','ort'):
        R,_=bt(L,mo);rap(R,f'{ad} {mo}')
print('saat ofset duyarliligi (7/14/30 cogun)')
print([round(float(np.prod(1+bt(E7,'cogun',o)[0])-1),3) for o in range(0,24,3)])
R,T=bt(E7,'cogun');import collections as CC
g=CC.defaultdict(float)
for r,t in zip(R,T):g[dt.datetime.fromtimestamp(t/1e3).strftime('%Y-%m')]+=r
print({k:round(v*100,1) for k,v in g.items()})
print('son sinyal',dict(zip(coins,sg(len(P)-1,E7,'cogun'))), [round(float(P[-1,j]/P[-1-24*7,j]-1),3) for j in range(4)])
# 2x
R2,_=bt(E7,'cogun',kal=2.0);rap(R2,'7/14/30 cogun 2x brut')
