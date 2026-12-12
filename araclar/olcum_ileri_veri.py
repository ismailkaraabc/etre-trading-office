"""Bütün gölge sonuçlarını bir kez çek, pickle'a yaz (canlı DB'yi tekrar tekrar yormamak için). Salt okunur."""
import json, pickle, sqlite3, sys, time
cik = sys.argv[1]
c = sqlite3.connect("file:veri/etre2.db?mode=ro", uri=True, timeout=60)
c.row_factory = sqlite3.Row
t0 = time.time()
print(c.execute("SELECT taraf, COUNT(*), MIN(acilis_ts), MAX(acilis_ts) FROM lab_sonuc GROUP BY 1").fetchall().__repr__()[:10])
for r in c.execute("SELECT taraf, COUNT(*) n, MIN(acilis_ts) a, MAX(acilis_ts) b FROM lab_sonuc WHERE kaynak<>'gecmis' GROUP BY 1"):
    print(r["taraf"], r["n"], time.strftime("%d.%m.%Y", time.localtime(r["a"])), "→", time.strftime("%d.%m.%Y", time.localtime(r["b"])))
S, K = [], []
for r in c.execute("""SELECT l.pozisyon_id pid, l.kol, l.sonuc, l.acilis_ts ts, l.cikis_ts cts, l.neden, p.varlik, p.yon, p.kaldirac, p.durum_json, s.trader_id tid, s.usd, s.kaynak, s.ekstra, s.karar, s.karar_neden, l.taraf
       FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id
       WHERE l.kaynak<>'gecmis' AND l.sonuc IS NOT NULL AND instr(l.kol, ':')=0"""):
    try:
        dj = json.loads(r["durum_json"] or "{}")
    except ValueError:
        dj = {}
    oz = dj.get("oz") or {}
    d = {"pid": r["pid"], "kol": r["kol"], "y": float(r["sonuc"]), "ts": r["ts"], "cts": r["cts"], "neden": r["neden"], "tok": r["varlik"], "tid": r["tid"],
         "usd": float(r["usd"] or 0), "kaynak": r["kaynak"], "karar": r["karar"], "kn": r["karar_neden"]}
    if r["taraf"] == "spot":
        d.update(yas=oz.get("yas"), mcap=oz.get("mcap"), puan=oz.get("puan"), d5=oz.get("d5"), lik=dj.get("lik"), ausd=dj.get("ausd"))
        S.append(d)
    else:
        try:
            e = json.loads(r["ekstra"] or "{}")
        except ValueError:
            e = {}
        d.update(yon=r["yon"], kal=float(r["kaldirac"] or 1), hesap=e.get("hesap"), tkal=e.get("kaldirac"))
        d["y"] = d["y"] / (d["kal"] or 1)            # fiyat getirisi
        K.append(d)
G = [dict(r) for r in c.execute("SELECT id, taraf, trader_id, varlik, yon, kaldirac, acilis_ts, kapanis_ts, maliyet, pnl, sonuc_pct, cikis_neden, durum_json, sinyal_id FROM pozisyon WHERE defter='ana' AND gercek=1 AND durum='kapali'")]
pickle.dump({"spot": S, "kal": K, "gercek": G, "ts": time.time()}, open(cik, "wb"))
print("spot", len(S), "kaldıraç", len(K), "gerçek", len(G), f"{time.time() - t0:.0f} sn")
