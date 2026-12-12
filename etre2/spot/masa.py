"""SPOT İŞLEM MASASI — ana defter: trader'ların ilk alımlarını kopyalar, kurallarla yönetir, satar.
30 Eki: spot.kopya_kaynak='havuz' -> izlenen her trader'ın ≥kopya_min_usd alımı (likidite ≥kopya_min_lik); 'oda' -> oda/deneme.

Giriş kontrolleri (sırayla, ilk tutan neden yazılır):
  ilk_alim değil (son 24 sa'te aynı trader aynı token aldı) · zaten açık · tekrar giriş beklemesi · toz alım ·
  geç sinyal · trader arada (aşırı uç fren) · dondurulabilir / vergili token · tutar/nakit/maruziyet ·
  fiyat bandı (+%1 / −%2, kendi tutarımızla alınmış GERÇEK teklif) · fiyat etkisi
Sim modu gerçek moddan yalnız son adımda ayrılır: teklif aynı, emir yerine dolum modeli.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path

from .. import kurallar as KR
from .. import muhasebe as MH
from ..fiyat import ENGEL_BAYRAK
from ..kurallar import Durum
from ..trader import IZLENIR, KOPYALANIR, ad
from ..yardim import kisa
from ..zincir import USDC, WSOL

log = logging.getLogger("spot.masa")
TEYITSIZ_SN = 25.0        # 23 Kas: satış teklifi alınamayan tetik bu kadar süre sürerse okunan fiyatla satılır
ELLE_KAPAT = Path(__file__).resolve().parents[2] / "veri" / "spot_kapat.istek"   # varsa izle() açık işlemlerin hepsini satar
YARIM_SN = 180         # bu kadar eski 'aciliyor' / numarasız bekleyen satış = yarım kalmış (çökme, yeniden başlatma)
AYNA_TEKRAR_SN = 1800  # 10 Kas: gerçekleşmeyen ayna satışı bu süre boyunca her fiyat turunda yeniden denenir
def _cikis_kayma(ayar, hata_n: int) -> int:
    """11 Kas: tam çıkışın kayma sınırı tekrar eden başarısızlıkta genişler: taban (satis_kayma_bps, 1500) -> 2500 -> 4000.
    Çöküşte %15 sınırı aşılınca işlem zincirde hatayla düşüyor ve aynı sınırla sonsuza dek yeniden deneniyordu."""
    taban = int(ayar.get("spot.satis_kayma_bps") or 1500)
    return max(taban, (taban, 2500, 4000)[min(max(hata_n, 0), 2)])


ROTA_YOK_SN = 1800     # 10 Kas: satış rotası bu süre boyunca hiç yoksa pozisyon sıfır gelirle kapatılır ('satilamaz')
TOKEN_YOK_SN = 600     # 10 Kas: gerçek satışta token cüzdanda bu süre boyunca hiç görünmezse pozisyon kapatılır ('cuzdanda_yok')


def _gercek_alim(d: dict, sol: float, birim: str = "SOL", sol_fiyat: float = 0.0) -> tuple[float, float, float, float]:
    """Zincirden okunan alım dolumu -> (token, maliyet, ücret, kira), pozisyonun hesap biriminde.
    SOL kasa: d['sol'] cüzdanın net SOL değişimi (ücret, bahşiş ve ATA kirası dahil); ücret = ağ ücreti + bahşiş (yürütücü
    ekler), kira = kalan fark (en çok bir ATA).
    USDC kasa (v3): maliyet = harcanan USDC (d['kote'] eksi); ücret SOL'den o anki kurla USDC'ye; kira 0 yazılır — kira SOL gaz
    bakiyesinden çıkar ve hesap kapanınca oraya döner, USDC kasasının parçası değildir (kasa nakdi zincirdeki USDC'dir)."""
    if birim == "USDC":
        ucret = (d.get("ucret") or 0) * sol_fiyat
        if d.get("kote") is not None and d["kote"] < 0:
            return d["miktar"], -d["kote"], ucret, 0.0
        # karşı para okunamadı (beklenmez): SOL değişimi kurla çevrilir; o da yoksa planlanan tutar
        harcanan = max(0.0, -(d.get("sol") or 0) - (d.get("ucret") or 0)) * sol_fiyat
        return d["miktar"], harcanan or sol, ucret, 0.0
    harcanan = max(0.0, -(d.get("sol") or 0) - (d.get("ara_kira") or 0))     # 30 Kas: ara rota hesabı kirası geri gelir
    ucret = d.get("ucret") or 0
    kira = min(0.0021, max(0.0, harcanan - sol - ucret))
    return d["miktar"], harcanan - kira - ucret, ucret, kira


def _gercek_satis(d: dict, birim: str = "SOL", sol_fiyat: float = 0.0) -> tuple[float, float]:
    """Satış dolumu -> (gelen, ücret), pozisyonun hesap biriminde. 24 Eki: d['sol'] ücret düşülmüş net gelirdi ve kapanışta
    ücret bir kez daha düşülüyordu (gerçek modda satış ücreti iki kez sayılıyordu); sim gibi brüt gelen + ayrı ücret.
    USDC kasa (v3): gelen = cüzdana giren USDC (d['kote']); ücret SOL'den o anki kurla USDC'ye."""
    if birim == "USDC":
        ucret = (d.get("ucret") or 0) * sol_fiyat
        if d.get("kote") is not None:
            return max(0.0, d["kote"]), ucret
        return max(0.0, (d.get("sol") or 0) + (d.get("ucret") or 0)) * sol_fiyat, ucret     # beklenmez: SOL'e satılmış
    ucret = d.get("ucret") or 0
    # 30 Kas: satışta Jupiter'in ara rota token'ı için açıp boş bıraktığı hesabın kirası gelirden düşmez (kira_iade geri alır)
    return max(0.0, (d.get("sol") or 0) + ucret + (d.get("ara_kira") or 0)), ucret


def _rota_yok(e: Exception) -> bool:
    """Jupiter teklif hatası kalıcı mı (rota yok / 400: token satılamıyor) yoksa geçici mi (sınır, ağ, 5xx)."""
    m = str(e)
    return "rota yok" in m or "HTTP 400" in m or "COULD_NOT_FIND" in m.upper()


class SpotMasa:
    def __init__(self, m):
        self.m = m                      # Motor: ayar, db, fiyat, jup, kasa, kayit, dolum, yurutucu
        self.kilit: dict[str, asyncio.Lock] = {}
        self.cikis_ts: dict[str, float] = {}
        self.son_alimlar: dict[int, list[float]] = {}
        self.say = {"sinyal": 0, "acilan": 0, "atlanan": 0, "kapanan": 0}
        self._hizli: set[int] = set()
        self._ayri: dict[int, tuple[float, int, bool]] = {}   # sinyal id -> (SOL, trader, deneme): tutarı ayrılmış girişler
        self._kural: dict[int, str | None] = {}               # 2 Kas: sinyal id -> açılış kuralı (kural_buyuk / kural_oran)
        self._pilot: set[int] = set()                         # 25 Kas: uçuştaki genç havuz pilot girişleri (sinyal id)
        self._oz: dict[int, dict] = {}                        # 10 Kas: sinyal id -> sinyal anı özellikleri (fiyat.ozellik + puan)
        # 10 Kas: "çıktığımız tokene tekrar_giris_dk içinde girme" beklemesi bellekteydi; her yeniden başlatmada (8 günde 42) sıfırlanıyordu
        try:
            # 27 Kas (Neon S3): yalnız geçerli moddaki (gerçek / sim) kapanışlar — sim kapanışı gerçek girişi 48 sa engellemesin
            for r in self.m.db.q("SELECT varlik, MAX(kapanis_ts) k FROM pozisyon WHERE taraf='spot' AND defter='ana'"
                                 " AND durum='kapali' AND gercek=? AND kapanis_ts>? GROUP BY varlik",
                                 # 27 Kas: bekleme 48 sa'e çıktı -> açılışta en az o kadar geriye yüklenir (öncesi sabit 4 sa)
                                 (1 if self.gercek else 0,
                                  time.time() - max(4 * 3600, float(self.m.ayar.get("spot.tekrar_giris_dk") or 0) * 60))):
                self.cikis_ts[r["varlik"]] = r["k"]
        except Exception:  # noqa: BLE001
            log.debug("çıkış zamanları yüklenemedi", exc_info=True)

    def havuz(self) -> bool:
        """30 Eki: kopya kaynağı havuz mu (izlenen her trader'ın büyük alımı) yoksa yalnız oda/deneme mi."""
        return self.m.ayar.get("spot.kopya_kaynak") == "havuz"

    def kopyalar(self, t: dict) -> bool:
        """Bu trader'ın alımı ana masaya gelir mi (satışlar her zaman gelir: açık pozisyonun aynası)."""
        # 27 Kas (kullanıcı: "Üçünü uygula"; Neon S7, doğrulandı): IZLENIR 'elendi'yi de içerir (lab ölçümü için) -> havuz modunda kadrodan
        # elenmiş (bot / scalper) trader'lar canlıda kopyalanıyordu. Gerçek: şu an elendi olanların 6 işlemi −0,115 SOL; gölge n26 −%6,1.
        # spot.kopya_elendi False iken elenmiş trader'ın ALIMI kopyalanmaz (satışları açık pozisyonun aynası olarak gelmeye devam eder).
        if t["durum"] == "elendi" and not self.m.ayar.get("spot.kopya_elendi"):
            return False
        return t["durum"] in KOPYALANIR or (self.havuz() and t["durum"] in IZLENIR)

    async def _likidite(self, mint: str) -> float | None:
        """Token likiditesi ($): 30 sn'den taze DEX bilgisi, yoksa DEX'ten iste, o da yoksa token tablosu (lab A grubu
        ile aynı kaynak sırası: durum_json.lik, yoksa token.likidite)."""
        b = self.m.fiyat.bilgi.get(mint)
        if not b or time.time() - b.get("ts", 0) > 30:
            try:
                b = (await self.m.fiyat.dex([mint])).get(mint) or b
            except Exception:  # noqa: BLE001
                pass
        if b and b.get("likidite") is not None:
            return float(b["likidite"])
        return self.m.db.val("SELECT likidite FROM token WHERE mint=?", (mint,))

    @property
    def gercek(self) -> bool:
        return self.m.ayar.get("genel.mod_spot") == "gercek"

    # ---- hesap birimi (v3): SOL ya da USDC. Defterdeki bütün tutarlar hesap birimindedir.
    @property
    def birim(self) -> str:
        return self.m.kasa.birim("spot")

    def _kote(self, birim: str | None = None) -> tuple[str, int]:
        """(karşı mint, 10^ondalık): alımın giriş, satışın çıkış parası."""
        return (USDC, 10 ** 6) if (birim or self.birim) == "USDC" else (WSOL, 10 ** 9)

    def _bup(self, p: dict, sol_fiyat: float) -> float:
        """Pozisyonun hesap biriminin $ fiyatı (pozisyon kendi birimiyle yönetilir: eski SOL işlemi SOL, yenisi USDC)."""
        return 1.0 if (p.get("birim") or "SOL") == "USDC" else sol_fiyat

    def _solkat(self, birim: str, sol_fiyat: float) -> float:
        """SOL tutarını (ağ ücreti, kira, toz eşiği) hesap birimine çeviren çarpan."""
        return sol_fiyat if birim == "USDC" else 1.0

    def _kilit(self, mint: str) -> asyncio.Lock:
        k = self.kilit.get(mint)
        if k is None:
            k = self.kilit[mint] = asyncio.Lock()
        return k

    def acik(self, mod: bool | None = None) -> list[dict]:
        """Açık ana defter pozisyonları. mod=None: hepsi (sim + gerçek; her biri kendi moduyla yönetilir)."""
        if mod is None:
            return self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik'")
        return self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik' AND gercek=?",
                           (1 if mod else 0,))

    # ------------------------------------------------------------------ sinyal
    async def sinyal(self, s: dict, t: dict, ilk: bool):
        """s: sinyal satırı (id, yon, varlik, usd, fiyat_usd, ts, oran, kaynak). t: trader."""
        if s["yon"] == "buy" and not self.kopyalar(t):
            return
        yk = getattr(self.m, "yasak", None)
        if s["yon"] == "buy" and yk is not None and yk.engelli(t):      # 3 Ara: engelli trader — gerçek alım yok, gölge sürer (yasak.py)
            return self._atla(s, t, "trader_engelli")
        self.say["sinyal"] += 1
        if s["yon"] == "buy":
            await self._giris(s, t, ilk)
        else:
            await self._ayna(s, t)

    def _karar(self, sid: int, karar: str, neden: str | None = None):
        self.m.db.x("UPDATE sinyal SET karar=?, karar_neden=? WHERE id=?", (karar, neden, sid))

    def _atla(self, s: dict, t: dict, neden: str, ayrinti: str = ""):
        self.say["atlanan"] += 1
        self._karar(s["id"], "atlandi", neden)
        if neden not in ("ilk_alim_degil", "acik_var", "kucuk_alim", "dusuk_likidite", "trader_engelli"):
            self.m.db.olay("atla", f"{ad(t)} · {s.get('sembol') or kisa(s['varlik'])} · {neden} {ayrinti}".strip(),
                           taraf="spot", kim=str(t["id"]), veri={"sinyal": s["id"], "neden": neden}, onem=0)

    async def _giris(self, s: dict, t: dict, ilk: bool):
        A, mint = self.m.ayar, s["varlik"]
        sp = A["spot"]
        if not ilk:
            return self._atla(s, t, "ilk_alim_degil")
        if A.get("genel.durdur_spot"):
            return self._atla(s, t, "durduruldu")
        havuz = self.havuz()
        oran_ac = havuz and bool(sp.get("oran_kural"))
        bantlar = [b for b in (sp.get("ek_bantlar") or []) if len(b) == 3] if havuz else []
        taban = min([sp["kopya_min_usd"]] + ([sp["oran_min_usd"]] if oran_ac else []) + [float(b[0]) for b in bantlar])
        # 28 Kas: SPOT CEPLERİ (spot/cep.py). Çekirdek kuralın elediği sinyal (küçük alım / sığ havuz / genç havuz / trend)
        # koşucu cebinin süzgecinden geçerse küçük sabit boyla, kendi çıkış kuralıyla açılır. `red` = çekirdeğin eleme nedeni.
        cepm = getattr(self.m, "spot_cep", None)
        kucuk = bool(havuz and round(s.get("usd") or 0, 2) < taban)   # 5 Kas: 2999,999999$ gibi kayan nokta artığı 3000$ sayılır
        if kucuk and not (cepm and (cepm.on_eleme(s, t) or cepm.on_eleme_secim(s, t) or cepm.on_eleme_onay(s, t))):
            return self._atla(s, t, "kucuk_alim")
        # 24 Kas: pump akışından (zincir-pump; ortak RPC, ~17–20 sn geriden) gelen alımı kopyalama anahtarı. Ölçüm (ana kol,
        # 25 Eki+): lik ≥30k n42 / 23 token ort −%13,4 (yarılar −13,8 / −13,1, GA [−22,7, −6,5]); canlı küme n13 −%12,4;
        # gerçek 4 işlem −0,084 SOL. Aynı kümede zincir-ws n475 +%4,5. Gölgeler (lab) açılmaya devam eder.
        if s.get("kaynak") == "zincir-pump" and not sp.get("kopya_pump_kaynak", True):
            return self._atla(s, t, "pump_kaynak")
        async with self._kilit(mint):
            # 24 Eki: uçuştaki / sonucu belirsiz gerçek alım da "açık" sayılır (yoksa ikinci trader aynı tokeni ikinci kez alıyordu)
            if self.m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='spot' AND defter='ana'"
                             " AND durum IN ('acik','aciliyor','belirsiz') AND varlik=? AND gercek=?",
                             (mint, 1 if self.gercek else 0), 0):
                return self._atla(s, t, "acik_var")
            if mint not in self.cikis_ts and float(sp["tekrar_giris_dk"]) * 60 > 4 * 3600:
                # 27 Kas: bekleme açılışta yüklenen pencereden uzun olabilir (ayar sıcak değişti) -> bellekte yoksa defterden bak
                # (ix_poz_varlik_acik; yalnız önceki süzgeçleri geçen sinyallerde çalışır)
                k = self.m.db.val("SELECT MAX(kapanis_ts) FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='kapali'"
                                  " AND varlik=? AND gercek=?", (mint, 1 if self.gercek else 0), 0)
                self.cikis_ts[mint] = float(k or 0)        # 0 = çıkış yok (önbellek; saatlik budamada silinir, yeniden okunur)
            if time.time() - self.cikis_ts.get(mint, 0) < sp["tekrar_giris_dk"] * 60:
                return self._atla(s, t, "tekrar_giris", f"(son çıkış {(time.time() - self.cikis_ts.get(mint, 0)) / 3600:.1f} sa önce)")
            if (s.get("usd") or 0) < sp["min_trader_usd"]:
                return self._atla(s, t, "toz_alim", f"({(s.get('usd') or 0):.0f}$)")
            kural = None
            lik = 0.0
            red: tuple[str, str] | None = None      # 28 Kas: çekirdeğin eleme nedeni (koşucu cebi denenir)
            cek_kapali = bool(cepm) and not cepm.cekirdek_acik()     # 2 Ara: iyi piyasada gösterge açılınca çekirdek de işlem yapar
            cep, cep_oran = None, None
            if havuz:
                lik = await self._likidite(mint) or 0.0
                usd = round(s.get("usd") or 0, 2)
                if kucuk:
                    red = ("kucuk_alim", "")
                elif usd >= sp["kopya_min_usd"] and lik >= sp["kopya_min_lik"]:
                    kural = "kural_buyuk"
                elif any(float(a) <= usd < float(b) and lik >= float(lk) for a, b, lk in bantlar):
                    kural = "kural_bant"           # 2 Kas: ek alım bandı (ör. 1000–2000$, likidite ≥30k)
                elif oran_ac and usd >= sp["oran_min_usd"] and lik >= sp["oran_min_lik"] and usd / lik >= sp["oran_min"]:
                    kural = "kural_oran"           # 2 Kas: alım havuzun ≥%10'u (likidite ≥10k)
                else:
                    red = ("dusuk_likidite", f"({lik / 1000:.0f}k$)")
                # 19 Kas (kullanıcı onayı, iki yarılı doğrulama): 1 M $+ likiditede kopya artı getirmiyor -> girme. Lab (masa kümesi):
                # dışlanınca teklif kolu +1,25 / +0,48 puan (ilk / son yarı), okunan +2,23 / +0,64 (GA +0,28..+2,52).
                maks_lik = float(sp.get("kopya_maks_lik") or 0)
                if red is None and maks_lik > 0 and lik > maks_lik:
                    # 1 Ara (dış göz / Neon, doğrulandı): bu çekirdek süzgeci erken dönüyordu -> çekirdek KAPALIYKEN de ≥ kopya_min_usd
                    # büyük alımlar onay cebine hiç ulaşmıyordu (aynı tokende 2.999 $ ulaşırken). Onay ölçümü (lab 'kopya') bu süzgeci
                    # içermiyor. Çekirdek kapalıysa eleme nedeni olur, cep yolu denenir.
                    if not cek_kapali:
                        return self._atla(s, t, "yuksek_likidite", f"({lik / 1e6:.1f} M$ > {maks_lik / 1e6:g} M$)")
                    red = ("yuksek_likidite", f"({lik / 1e6:.1f} M$ > {maks_lik / 1e6:g} M$)")
            # 5 Kas: tokende son taze_saat içinde başka büyük alım varsa sinyal bayat (aynı balinanın tekrar turları zarar ediyor)
            if havuz and float(sp.get("taze_saat") or 0) > 0:
                sts = s.get("ts") or time.time()
                n = self.m.db.val("SELECT COUNT(*) FROM sinyal WHERE taraf='spot' AND yon='buy' AND varlik=? AND usd>=?"
                                  " AND ts>=? AND ts<? AND id!=?",
                                  (mint, sp["taze_usd"], sts - float(sp["taze_saat"]) * 3600, sts - 1, s.get("id") or 0), 0) or 0
                if n:
                    if not cek_kapali:
                        return self._atla(s, t, "taze_degil", f"({n} büyük alım / {sp['taze_saat']:g} sa)")
                    red = red or ("taze_degil", f"({n} büyük alım / {sp['taze_saat']:g} sa)")   # 1 Ara: aynı (çekirdek süzgeci)
            # 10 Kas: iki giriş süzgeci — ikisi de sinyal ANINDA bilinen bilgiyle (gelecek sızıntısı yok; ölçüm DURUM.md 10 Kas).
            #   kopya_min_puan: trader'ın o anki puanı eşiğin altındaysa girilmez (puanı henüz olmayan yeni trader geçer).
            #     29 Eki–9 Kas kural gölgeleri, sinyal anı puanı <45: gerçek teklif kolu −%3,7 (n51), ≥45: +%3,1 (n141).
            #   trend_suzgec: tokenın son trend_saat saatteki değişimi (kendi mumlarımız) ≤ trend_min_pct ise girilmez
            #     (düşen bıçak); ölçülemiyorsa geçer. 12 sa eksi: teklif kolu −%2,0 (n52), artı ya da bilinmeyen: +%2,5 (n140).
            #   İkisi birlikte elenenler −%3,6 (n86); geçenler +%1,9 (n103) ama en iyi 3 işlem hariç ≈ 0 -> ileri testte (ayar.py notu).
            oz: dict = {}
            pilot = False
            if havuz:
                try:
                    oz = self.m.fiyat.ozellik(mint, float(sp.get("trend_saat") or 12))
                except Exception as e:  # noqa: BLE001
                    # 27 Kas (Neon S14): okuma HATASINDA trend / fırlamış token / genç havuz süzgeçleri sessizce atlanıyordu
                    # (fail-open). Gerçek parada girilmez; özelliği hiç olmayan (yeni) token eskisi gibi geçer (None değerler).
                    log.warning("spot özellik okunamadı %s: %r -> girilmedi", mint[:8], e)
                    return self._atla(s, t, "ozellik_hata", str(e)[:60])
                if t.get("puan") is not None:
                    oz["puan"] = round(float(t["puan"]), 1)
                mp = float(sp.get("kopya_min_puan") or 0)
                if mp > 0 and t.get("puan") is not None and float(t["puan"]) < mp and not (cepm and cepm.on_eleme_secim(s, t)):
                    return self._atla(s, t, "dusuk_puan", f"(puan {float(t['puan']):.0f} < {mp:g})")
                if red is None and sp.get("trend_suzgec") and oz.get("m") is not None \
                        and oz["m"] <= float(sp.get("trend_min_pct") or 0) / 100:
                    red = ("dusen_trend", f"({float(sp.get('trend_saat') or 12):g} sa %{oz['m'] * 100:+.1f})")
                # 27 Kas (kullanıcı): FIRLAMIŞ TOKEN — 12 sa değişimi ≥ trend_maks_pct ise girilmez. Ölçüm (DURUM 27 Kas 01:30): gerçek n34
                # %10+ iki yarıda eksi (≈ −0,27 SOL) ↔ <%10 n15 +%4,2; lab gerçek teklif kolu %10+ kovaları n3139 hepsi GA < 0; masa benzeri
                # %10+ n87 / 23 token −%5,4 (yarılar −5,7 / −5,1). %10 altı kanıtlı artı değil: zarar keser, kâr üretmez.
                tx = float(sp.get("trend_maks_pct") or 0)
                if red is None and tx > 0 and oz.get("m") is not None and oz["m"] >= tx / 100:
                    red = ("yukselen_trend", f"({float(sp.get('trend_saat') or 12):g} sa %{oz['m'] * 100:+.1f})")
                # 19 Kas (2. dış inceleme + ölçüm): havuzu kopya_min_yas_sa saatten genç tokende yeni giriş yok. Masa kümesi, gerçek
                # teklif kolu (10–19 Kas, yaş bilinen 93 gölge): <168 sa −%22,8 (n20, 15 token, token kümeli GA [−33, −9]; 1. yarı
                # −%26,3, 2. yarı −%12,3), geri kalan +%2,4. Yaş bilinmiyorsa geçer.
                min_yas = float(sp.get("kopya_min_yas_sa") or 0)
                if red is None and min_yas > 0 and oz.get("yas") is not None and float(oz["yas"]) < min_yas:
                    # 25 Kas (kullanıcı: "Evet, dene"): GENÇ HAVUZ PİLOTU — havuzu genc_pilot_maks_yas_sa'dan genç tokende, fiyat
                    # trader'ınkinden kaçmışken küçük boyla giriş (ayrıntı _genc_pilot). Uygun değilse eski süzgeç.
                    pn = self._genc_pilot(oz) if s.get("fiyat_usd") else "genc_havuz"
                    if pn:
                        red = (pn, f"(havuz {float(oz['yas']):.0f} sa < {min_yas:g} sa)")
                    else:
                        pilot = True
                        oz["pilot"] = "genc"
                # 1 Ara (kullanıcı): çekirdek kural kapalıysa (cep.cekirdek_aktif False) çekirdeğin alacağı sinyal de cep yoluna gider
                if red is None and cepm and not cepm.cekirdek_acik():
                    red, pilot = ("cekirdek_kapali", ""), False
                    oz.pop("pilot", None)
                if red is not None:
                    # 28 Kas: çekirdek eledi -> koşucu cebi (piyasa değeri + trader puanı + cep sınırları; spot/cep.py)
                    ucus = len(self.__dict__.get("_cepu") or ())
                    # 29 Kas: önce SEÇİM cebi (trader kendi kopya getirisine göre seçili), sonra koşucu cebi
                    # 1 Ara: önce ONAY cebi (puan + fiyat hafif yukarı onayı; fark şartı teklif anında _fiyatla_ac'ta)
                    cep_oran, cn = cepm.onay(s, t, oz, lik, ucus) if cepm else (None, None)
                    cep_ad = "onay"
                    # 2 Ara: DÜŞÜK LİKİDİTE cebi — onay almadıysa (ret nedeni verse bile) dusuk_likidite elemesi buraya düşer
                    if cep_oran is None and cepm and red[0] == "dusuk_likidite":
                        lo, lcn = cepm.likidite(s, t, oz, lik, ucus)
                        if lo is not None or lcn:
                            cep_oran, cn, cep_ad = lo, lcn, "likidite"
                    if cep_oran is None and not cn:
                        cep_oran, cn = cepm.secim(s, t, oz, lik, ucus) if cepm else (None, None)
                        cep_ad = "secim"
                    if cep_oran is None and not cn:
                        cep_oran, cn = cepm.kosucu(s, t, oz, lik, ucus) if cepm else (None, None)
                        cep_ad = "kosucu"
                    if cep_oran is None:
                        if cn and cepm:
                            cepm.say[cn] = cepm.say.get(cn, 0) + 1
                        return self._atla(s, t, cn or red[0], red[1] if not cn else "")
                    cep, kural = cep_ad, f"cep_{cep_ad}"
                    oz["cep"] = cep_ad
                    if cep_ad == "secim":
                        sk = cepm.secili(t) or {}
                        oz["secim_ort"], oz["secim_n"] = sk.get("ort"), sk.get("n")
            _ek = s.get("ekstra")
            _ek = json.loads(_ek) if isinstance(_ek, str) else (_ek or {})
            if _ek.get("trader_satti_gec"):
                # 12 Kas: geç gelen akış alımında trader tokenın yarıdan fazlasını çoktan satmış
                return self._atla(s, t, "trader_satti", "(akış geç geldi, trader çoktan sattı)")
            # 12 Kas: 'ilk alım' denetimi yalnız bizim kaydettiğimiz sinyalleri bilir (izleme dışındayken alınmış pozisyonu
            # göremez). Akış alımında trader'ın zincir bakiyesi okunuyor: bakiye bu alımın 1,5 katından fazlaysa önceden de
            # tutuyordu -> ek alım, ilk alım değil.
            try:
                _bak, _alinan = float(_ek.get("trader_bakiye") or 0), float(_ek.get("alinan") or 0)
            except (TypeError, ValueError):
                _bak = _alinan = 0.0
            if _alinan > 0 and _bak > _alinan * 1.5:
                return self._atla(s, t, "ilk_alim_degil", "(zincir bakiyesi: trader önceden de tutuyordu)")
            gec = time.time() - (s.get("ts") or time.time())
            # 22 Eki: fiyatı bilinen sinyalde sınır geniş (bant karar verir); fiyatsız akış alımında bant yok -> kısa sınır
            fiyatsiz = not s.get("fiyat_usd") and s.get("kaynak") == "akis"
            if gec > sp["akis_maks_gecikme_sn" if fiyatsiz else "maks_gecikme_sn"]:
                return self._atla(s, t, "gec_sinyal", f"({gec:.0f} sn)")
            if (t.get("ara_bitis") or 0) > time.time():
                return self._atla(s, t, "trader_arada")
            if self._patlama(t):
                return self._atla(s, t, "patlama_freni")
            # 26 Eki: kalabalık token — son uzlasi_dk içinde başka izlenen trader'lar da aldıysa geç kalmışız
            # (lab iki yarıda + taze fiyatlı alt küme + ana defter aynı yönde: 4+ kişi ana defterde −%14 vs −%5)
            if sp["maks_uzlasi"] > 0 and cep not in ("secim", "onay", "likidite"):   # 1 Ara: onay cebinde de aranmaz (gölgede yoktu)       # 29 Kas: seçim cebinde kalabalık şartı aranmaz (seçili küme birlikte alıyor)
                sts = s.get("ts") or time.time()
                n = self.m.db.val("SELECT COUNT(DISTINCT trader_id) FROM sinyal WHERE taraf='spot' AND yon='buy' AND varlik=?"
                                  " AND ts>=? AND ts<? AND trader_id!=?",
                                  (mint, sts - sp["uzlasi_dk"] * 60, sts, t["id"]), 0) or 0
                if n >= sp["maks_uzlasi"]:
                    return self._atla(s, t, "kalabalik", f"({n} trader / {sp['uzlasi_dk']:g} dk)")
            # 19 Kas (kullanıcı onayı, iki yarılı doğrulama): son 24 sa'te tokende ≥1000 $ alan FARKLI izlenen trader sayısı
            # spot.kalabalik_24sa ve üstüyse girme. Lab (masa kümesi): 30+ dışlanınca teklif kolu +0,88 / +1,62 puan (ilk / son yarı),
            # okunan kol +0,63 / +1,75 (GA +0,35..+2,69). Lab gölgeleri süzgeçten bağımsız ölçülmeye devam eder.
            k24 = int(sp.get("kalabalik_24sa") or 0)
            if k24 > 0 and cep not in ("onay", "likidite"):   # 2 Ara: likidite ölçümünde de yoktu
                sts = s.get("ts") or time.time()
                n24 = self.m.db.val("SELECT COUNT(DISTINCT trader_id) FROM sinyal WHERE taraf='spot' AND yon='buy' AND varlik=?"
                                    " AND usd>=1000 AND kaynak!='zincir-pump' AND ts>=? AND ts<?", (mint, sts - 86400, sts), 0) or 0
                if n24 >= k24:
                    return self._atla(s, t, "kalabalik_24sa", f"({n24} trader / 24 sa ≥ {k24})")
            try:
                ond, prog = await self.m.fiyat.ondalik(mint)
            except Exception:  # noqa: BLE001
                return self._atla(s, t, "token_okunamadi")
            tk = self.m.fiyat.token(mint)
            if tk.get("dondurulabilir"):
                return self._atla(s, t, "dondurulabilir")
            if (tk.get("vergi_bps") or 0) > 100:
                return self._atla(s, t, "vergili_token")
            if sp.get("guvenlik", True):
                try:
                    risk = await self.m.fiyat.guvenlik(mint)
                except Exception:  # noqa: BLE001
                    return self._atla(s, t, "token_okunamadi")
                engel = [x for x in risk if x in ENGEL_BAYRAK]
                if engel:
                    return self._atla(s, t, "riskli_token", f"({', '.join(engel)})")
            if sp.get("engel_yogun_arz"):
                yogun = await self._arz_kontrol(mint, float(sp.get("yogun_arz_pct", 60.0)))
                if yogun:
                    return self._atla(s, t, "yogun_arz", "(arz dağılımı okunamadı)" if yogun == float("inf")
                                      else f"(%{yogun:.1f} tek cüzdanda)")
            deneme = t["durum"] == "deneme" and not havuz      # havuzda koltuk yok: herkes aynı tutar
            # 26 Eki: oda üyesi spot.oda_kat ile (terfi sonrası sonuç terfi öncesini öngörmüyor; oda = deneme tutarı)
            carpan = self._ikna(s.get("usd") or 0) * (A.get("boyut.deneme_kat") if deneme else A.get("spot.oda_kat"))
            oran = self._oran(s.get("usd") or 0, lik)
            if pilot:
                kat = float(sp.get("genc_pilot_boy_kat") or 0.25)
                oran, carpan, kural = (oran * kat if oran is not None else None), carpan * kat, "genc_pilot"
            elif cep in ("kosucu", "secim", "onay", "likidite"):
                oran, carpan = cep_oran, 1.0            # 28 Kas: koşucu cebi kasanın sabit küçük yüzdesi (kanıt çarpanı uygulanmaz)
            elif cepm:
                ck = cepm.kat_cekirdek()                # 28 Kas: çekirdek cep, dönem anahtarı kapalıyken küçük boy
                oran, carpan = (oran * ck if oran is not None else None), carpan * ck
            sol, engel = self.m.kasa.tutar("spot", carpan, deneme=deneme, trader_id=t["id"],
                                           bekleyen=self._bekleyen(t["id"]), oran=oran,
                                           lik_usd=lik)
            if engel:
                return self._atla(s, t, engel, f"({sol:.3f} {self.birim})")
            # tutar ayrıldı: teklif/alım sürerken başka token sinyali aynı nakdi kullanamaz (pozisyon satırı yazılınca bırakılır)
            self._ayri[s["id"]] = (sol, t["id"], deneme)
            self._kural[s["id"]] = kural
            self._oz[s["id"]] = oz
            if pilot:
                self.__dict__.setdefault("_pilot", set()).add(s["id"])
            if cep:
                self.__dict__.setdefault("_cepu", set()).add(s["id"])
                self.__dict__.setdefault("_cep_ad", {})[s["id"]] = cep
            try:
                await self._fiyatla_ac(s, t, mint, sol, ond, fiyatsiz)
            finally:
                self.__dict__.setdefault("_pilot", set()).discard(s["id"])
                self.__dict__.setdefault("_cepu", set()).discard(s["id"])
                self.__dict__.setdefault("_cep_ad", {}).pop(s["id"], None)
                self._ayri.pop(s["id"], None)
                self._kural.pop(s["id"], None)
                self._oz.pop(s["id"], None)

    def _genc_pilot(self, oz: dict) -> str | None:
        """25 Kas — genç havuz pilotu. Döner: None = pilot girişi yapılabilir; aksi halde atlama nedeni.
        Neden: büyük kazançların çoğu (son 14 günde 54'ün 44'ü) 7 günden genç havuzlarda ve 19 Kas süzgeci hepsini eliyor; fiyat
        bandı içinde alınabilenler zararda (gerçek teklif kolu n61 −%19,5) ama fiyat KAÇARKEN girilenler eldeki 3 günlük veride
        piyango gibi: n10 → 4 işlem +%90..+%185, 6 işlem −%34..−%100 (stop korumuyor), ort +%9,9 (olcum_genc_momentum.py).
        Gölge ölçümü stopun delinmesini / rug'ı göremediği için küçük boylu GERÇEK deneme: boy × genc_pilot_boy_kat, aynı anda en
        çok genc_pilot_maks_acik pozisyon; genc_pilot_maks_islem kapanış ya da −genc_pilot_maks_zarar (hesap birimi) sonra durur."""
        sp = self.m.ayar["spot"]
        if not sp.get("genc_pilot") or oz.get("yas") is None or float(oz["yas"]) >= float(sp.get("genc_pilot_maks_yas_sa") or 24):
            return "genc_havuz"
        db = self.m.db
        bas = float(db.meta("genc_pilot_bas") or 0)
        if not bas:
            bas = time.time()
            db.meta_yaz("genc_pilot_bas", bas)
        P = []
        for p in db.q("SELECT durum, pnl, durum_json FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=? AND acilis_ts>=?",
                      (1 if self.gercek else 0, bas - 1)):
            try:
                if (json.loads(p["durum_json"] or "{}").get("oz") or {}).get("pilot") == "genc":
                    P.append(p)
            except ValueError:
                continue
        kap = [p for p in P if p["durum"] == "kapali"]
        net = sum(p["pnl"] or 0 for p in kap)
        if len(kap) >= int(sp.get("genc_pilot_maks_islem") or 30) or net <= -float(sp.get("genc_pilot_maks_zarar") or 0.25):
            if not db.meta("genc_pilot_bitti"):
                db.meta_yaz("genc_pilot_bitti", time.time())
                db.olay("uyari", f"Genç havuz pilotu bitti: {len(kap)} işlem, net {net:+.4f} {self.birim}. Yeni pilot girişi yapılmıyor; "
                                 "sonuca göre karar bekliyor.", taraf="spot", onem=3)
            return "pilot_bitti"
        acik = sum(1 for p in P if p["durum"] in ("acik", "aciliyor", "belirsiz")) + len(self.__dict__.get("_pilot") or ())
        if acik >= int(sp.get("genc_pilot_maks_acik") or 2):
            return "pilot_dolu"
        return None

    def _bekleyen(self, tid: int) -> dict:
        v = list(self._ayri.values())
        return {"top": sum(x[0] for x in v), "trader": sum(x[0] for x in v if x[1] == tid),
                "deneme": sum(x[0] for x in v if x[2])}

    async def _fiyatla_ac(self, s, t, mint, sol, ond, fiyatsiz):
        sp = self.m.ayar["spot"]
        # fiyat bandı: KENDİ tutarımızla gerçek teklif
        kmint, kond = self._kote()
        try:
            q = await self.m.jup.teklif(kmint, mint, int(sol * kond), int(sp["alim_kayma_bps"]))
        except Exception as e:  # noqa: BLE001
            return self._atla(s, t, "teklif_yok", str(e)[:60])
        su = await self.m.fiyat.sol_usd()
        if self.birim == "USDC":
            su = 1.0                       # su = hesap biriminin $ fiyatı (aşağıda sol × su = işlemin $ tutarı)
        token_q = int(q["outAmount"]) / 10 ** ond
        bizim = sol * su / token_q if token_q else None
        tf = s.get("fiyat_usd")
        if not bizim:
            return self._atla(s, t, "teklif_yok")
        pilot = s.get("id") in (self.__dict__.get("_pilot") or ())
        if tf:
            fark = bizim / tf - 1
            # 25 Kas: genç havuz pilotunda üst bant geniş (genc_pilot_bant_ust_pct) ve fiyatın KAÇMIŞ olması şart
            # (genc_pilot_min_fark_pct): bant içinde alınabilen genç havuz tokenleri ölçümde belirgin zararda.
            ust = float(sp.get("genc_pilot_bant_ust_pct") or 100) if pilot else sp["bant_ust_pct"]
            gec_sn = time.time() - (s.get("ts") or time.time())
            kacan = False
            if fark > ust / 100:
                # 2 Ara 23:00 (kullanıcı "Evet, %1 ile aç"): KAÇAN cebi — onay adayı, yaşı bilinmeyen tokende teklif bandın üstünde
                # -> reddetmek yerine en küçük boyla girilir (spot/cep.py: kacan; gölge 'kopyab' ölçümü). Teklif küçük boyla yenilenir.
                cepm = getattr(self.m, "spot_cep", None)
                sid = s.get("id")
                ko, kn = (None, None)
                if cepm and not pilot and (self.__dict__.get("_cep_ad") or {}).get(sid) == "onay":
                    ko, kn = cepm.kacan(self._oz.get(sid) or {}, fark, gec_sn)
                if ko is None:
                    if kn:
                        cepm.say[kn] = cepm.say.get(kn, 0) + 1
                        return self._atla(s, t, kn)
                    return self._atla(s, t, "bant_ust", f"(+%{fark*100:.1f})")
                sol = sol * ko / max(1e-9, float(cepm.C["onay_boy_pct"]) / 100.0)
                try:
                    q = await self.m.jup.teklif(kmint, mint, int(sol * kond), int(sp["alim_kayma_bps"]))
                except Exception as e:  # noqa: BLE001
                    return self._atla(s, t, "teklif_yok", str(e)[:60])
                token_q = int(q["outAmount"]) / 10 ** ond
                if not token_q:
                    return self._atla(s, t, "teklif_yok")
                bizim = sol * su / token_q
                fark = bizim / tf - 1
                # 3 Ara (dış inceleme, doğrulandı): tavan ve tazelik YENİLENEN teklifte de sınanır (ilk +%30, ikinci +%350
                # iken giriliyordu). İkinci teklif banda dönmüşse giriş sürer: boy küçültüldüğü için işlem yine kaçan cebinindir.
                gec_sn = time.time() - (s.get("ts") or time.time())
                if not cepm.kacan_sinir(fark, gec_sn):
                    return self._atla(s, t, "bant_ust", f"(kaçan: yenilenen teklif +%{fark*100:.1f}, {gec_sn:.0f} sn)")
                kacan = True
                self._cep_ad[sid] = "kacan"
                self._kural[sid] = "cep_kacan"
                if self._oz.get(sid) is not None:
                    self._oz[sid]["cep"] = "kacan"
                    self._oz[sid]["kacan_fark"] = round(fark, 5)
                if sid in self._ayri:
                    self._ayri[sid] = (sol, *self._ayri[sid][1:])
            if fark < -sp["bant_alt_pct"] / 100:
                return self._atla(s, t, "bant_alt", f"(−%{abs(fark)*100:.1f})")
            if pilot and fark <= float(sp.get("genc_pilot_min_fark_pct") or 10) / 100:
                return self._atla(s, t, "genc_havuz", f"(pilot: fiyat kaçmamış, +%{fark*100:.1f})")
            if not pilot and not kacan and gec_sn > 10.0 and fark > 0.025:
                return self._atla(s, t, "bant_ust", f"(gecikmeli sıçrama +%{fark*100:.1f})")
        elif fiyatsiz:
            fark = None                    # akış: trader fiyatı yok, tazelik akis_maks_gecikme_sn ile sağlandı
        else:
            return self._atla(s, t, "bant_bilinmiyor", "(trader fiyatı yok)")
        # 1 Ara: ONAY cebi — fiyat trader'ın %onay_fark_alt–ust üstünde mi; gölgeyle (spot/lab._ac_yaz) AYNI yoldan: ≤3 sn taze DEX
        # fiyatı, yoksa kendi teklifimiz; trader'ın altı 0 sayılır (fiyat yerinde / aşağıdaysa takip yok -> girilmez).
        if (self.__dict__.get("_cep_ad") or {}).get(s.get("id")) == "onay":
            if not self.m.spot_cep.C.get("onay_aktif"):
                return self._atla(s, t, "onay_kapali", "(yalnız kaçan cebi açık; fiyat bant içinde)")
            if not tf:
                return self._atla(s, t, "onay_fark", "(trader fiyatı yok)")
            b = self.m.fiyat.bilgi.get(mint)
            if not b or time.time() - b.get("ts", 0) > 3:
                try:
                    b = (await self.m.fiyat.dex([mint])).get(mint)
                except Exception:  # noqa: BLE001
                    b = None
            px = float(b["fiyat"]) if b and b.get("fiyat") else bizim
            of = max(px, tf) / tf - 1
            if self._oz.get(s["id"]) is not None:
                self._oz[s["id"]]["onay_fark"] = round(of, 5)
            if not self.m.spot_cep.onay_fark_uygun(of):
                return self._atla(s, t, "onay_fark", f"(%{of * 100:+.2f})")
        etki = abs(float(q.get("priceImpactPct") or 0)) * 100
        if etki > sp["maks_fiyat_etkisi_pct"]:
            return self._atla(s, t, "fiyat_etkisi", f"(%{etki:.1f})")
        # 2 Kas: satılabilirlik (honeypot) — alacağımız tokenın hemen geri satış teklifi; rota yoksa ya da gidiş-dönüş
        # kaybı çok büyükse girme (sim ve gerçek aynı kontrol)
        gd = float(sp.get("maks_gidis_donus_pct") or 0)
        qs = None
        if gd > 0:
            try:
                qs = await self.m.jup.teklif(mint, kmint, int(q["outAmount"]), int(sp["satis_kayma_bps"]))
                geri = int(qs["outAmount"]) / kond
            except Exception as e:  # noqa: BLE001
                if _rota_yok(e):
                    return self._atla(s, t, "satilamaz", "(geri satış rotası yok)")
                # 12 Kas akşam (kullanıcı: sim/gerçek ayrımı kalksın): kontrol yapılamadıysa sim de girmez
                return self._atla(s, t, "satilamaz", "(geri satış teklifi alınamadı)")
            if geri < sol * (1 - gd / 100):
                return self._atla(s, t, "satilamaz", f"(gidiş-dönüş −%{(1 - geri / sol) * 100:.1f})")
            # 11 Kas: büyük tutarda çıkışın kendi fiyat etkisi (giriş etkisi ayrıca ölçülüyordu, satış ölçülmüyordu)
            se = abs(float((qs or {}).get("priceImpactPct") or 0)) * 100
            if se > float(sp.get("maks_satis_etkisi_pct") or 100):       # 12 Kas akşam: sim de aynı kural
                return self._atla(s, t, "fiyat_etkisi", f"(satış %{se:.1f})")
        await self._ac(s, t, mint, sol, q, token_q, su, fark, ond)

    def budama(self):
        """24 Eki: token başı çıkış zamanı ve trader başı son alımlar sözlükleri sınırsız büyüyordu (saatte bir budanır)."""
        now = time.time()
        sp = self.m.ayar["spot"]
        self.cikis_ts = {k: v for k, v in self.cikis_ts.items() if now - v < sp["tekrar_giris_dk"] * 60 * 2}
        self.son_alimlar = {k: [x for x in v if now - x < sp["patlama_dk"] * 60] for k, v in self.son_alimlar.items()}
        self.son_alimlar = {k: v for k, v in self.son_alimlar.items() if v}

    def _oran(self, usd: float = 0.0, lik: float = 0.0) -> float | None:
        """2 Kas: her işlem kasanın sabit spot.kasa_pct yüzdesi.
        8 Kas: Kademeli boyut (A+ sinyal: usd >= 5000 ve lik >= 100k -> spot.kasa_pct_a; standart -> spot.kasa_pct).
        0 = None = eski boyut."""
        pct_a = float(self.m.ayar.get("spot.kasa_pct_a") or 0)
        pct = float(self.m.ayar.get("spot.kasa_pct") or 0)
        rk = self.m.risk.carpan("spot") if getattr(self.m, "risk", None) else 1.0     # v3: kanıta bağlı boy
        if pct_a > 0 and usd >= 5000 and lik >= 100000:
            return pct_a / 100 * rk
        return pct / 100 * rk if pct > 0 else None

    async def _arz_kontrol(self, mint: str, esik_pct: float) -> float | None:
        if not hasattr(self.m.fiyat, "en_buyuk_arz"):
            return None
        try:
            pay = await self.m.fiyat.en_buyuk_arz(mint)
            if pay is not None and pay >= esik_pct:
                return pay
        except Exception:  # noqa: BLE001
            return float("inf")                              # 12 Kas: okunamayan kontrol geçmiş sayılmaz (sim de aynı)
        return None

    def _ikna(self, usd: float) -> float:
        c = 1.0
        for esik, kat in self.m.ayar.get("boyut.ikna") or []:
            if usd >= esik:
                c = float(kat)
        return c

    def _patlama(self, t: dict) -> bool:
        """Aşırı uç fren: patlama_dk içinde patlama_n+ ilk alım ya da açık işlemlerin çok büyük payı tek trader'da."""
        sp = self.m.ayar["spot"]
        now = time.time()
        lst = [x for x in self.son_alimlar.get(t["id"], []) if now - x < sp["patlama_dk"] * 60]
        lst.append(now)
        self.son_alimlar[t["id"]] = lst
        neden = None
        if len(lst) >= sp["patlama_n"]:
            neden = f"{sp['patlama_dk']} dk'da {len(lst)} yeni token"
        else:
            acik = self.acik(self.gercek)
            if len(acik) >= 5:
                pay = sum(1 for p in acik if p["trader_id"] == t["id"]) / len(acik)
                if pay > sp["tek_trader_oran"]:
                    neden = f"açık işlemlerin %{pay*100:.0f}'i bu trader'da"
        if neden:
            self.m.kayit.ara(t["id"], now + sp["patlama_ara_dk"] * 60, f"{sp['patlama_ara_dk']} dk ara: {neden}")
            return True
        return False

    async def _ac(self, s, t, mint, sol, q, token_q, su, fark, ond):
        now = time.time()
        sembol = s.get("sembol") or (self.m.fiyat.bilgi.get(mint) or {}).get("sembol") or kisa(mint)
        # 24 Eki: planlanan tutar satırda (maliyet) ve durum_json'da: kasa ayrımı sürer, çökme sonrası belirsiz_coz kurtarır
        plan = {"sol": sol, "su": su, "fark": fark, "teklif": token_q}
        # 1 Ara (dış göz / Neon, doğrulandı): özellikler / cep etiketi / kural satırda da tutulur. Önceden yalnız bellekteydi:
        # belirsiz_coz'un kurtardığı alım 'cep': 'onay' etiketini kaybediyor, onay bütçesine hiç sayılmıyordu.
        if self._oz.get(s.get("id")):
            plan["oz"] = self._oz[s["id"]]
        if self._kural.get(s.get("id")):
            plan["kural"] = self._kural[s["id"]]
        pid = self.m.db.ekle("pozisyon", dict(
            taraf="spot", defter="ana", trader_id=t["id"], varlik=mint, sembol=sembol, durum="aciliyor", acilis_ts=now,
            sinyal_id=s["id"], trader_fiyat=s.get("fiyat_usd"), gercek=1 if self.gercek else 0,
            deneme=1 if t["durum"] == "deneme" and not self.havuz() else 0, sol_usd_acilis=su, gecikme_sn=now - (s.get("ts") or now),
            birim=self.birim, maliyet=sol, durum_json=plan))
        self._ayri.pop(s["id"], None)              # ayrım artık satırda (çift sayılmasın)
        try:
            if self.gercek:
                # 10 Kas: yürütücü kendi (ikinci) teklifini alıp onu gönderir; o teklif de bandın içinde kalmalı. Alt sınır =
                # band tavanındaki fiyattan alınacak token (trader fiyatı biliniyorsa), yoksa denetlenen teklifin %3 altı.
                # 27 Kas DÜZELTME: genç havuz pilotunda tavan pilot bandıdır (_fiyatla_ac ile aynı). Öncesi her zaman %3 bandını
                # kullanıyordu; pilot girişi yalnız fiyat +%10'dan fazla kaçmışken açıldığından gerçekte HER pilot alımı
                # "gönderilecek teklif bandı aştı" ile iptal oluyordu (25–26 Kas: 5/5; sim bu satırdan geçmediği için girdi).
                tf = s.get("fiyat_usd")
                pilot = s.get("id") in (self.__dict__.get("_pilot") or ())
                ust = float(self.m.ayar.get("spot.genc_pilot_bant_ust_pct") or 100) if pilot \
                    else float(self.m.ayar.get("spot.bant_ust_pct"))
                if (self.__dict__.get("_cep_ad") or {}).get(s.get("id")) == "kacan":
                    # 2 Ara: kaçan cebi bandın üstünde girer -> tavan trader fiyatına göre değil, denetlenen teklifin %3 altı
                    # 3 Ara: cebin fark tavanı (kacan_maks_fark_pct) gönderilen teklifte de bağlar -> ikisinden sıkı olan
                    min_token = token_q * 0.97
                    mf = float(self.m.spot_cep.C.get("kacan_maks_fark_pct") or 0)
                    if tf and mf > 0:
                        min_token = max(min_token, sol * su / (tf * (1 + mf / 100)))
                elif tf:
                    min_token = sol * su / (tf * (1 + ust / 100))
                else:
                    min_token = token_q * 0.97
                r = await self.m.yurutucu.alim(mint, sol, pid, min_cikis=int(min_token * 10 ** ond))
                if r["durum"] == "belirsiz":
                    self.m.db.guncelle("pozisyon", pid, {"durum": "belirsiz", "durum_json": {"tx": r.get("islem_id"), **plan}})
                    self._karar(s["id"], "belirsiz", "onay bekleniyor")
                    self.m.db.olay("uyari", f"Gerçek alım sonucu belirsiz · {sembol} · mutabakat bekleniyor", taraf="spot",
                                   onem=3)
                    return
                if r["durum"] != "tamam":
                    self.m.db.guncelle("pozisyon", pid, {"durum": "iptal", "maliyet": None,
                                                         "cikis_neden": f"alım {r['durum']}"})
                    self._karar(s["id"], "basarisiz", r["durum"])
                    self.m.db.olay("uyari", f"Gerçek alım başarısız · {sembol} · {r['durum']}", taraf="spot", onem=3)
                    return
                d = r["sonuc"]
                token, maliyet, ucret, kira = _gercek_alim(d, sol, self.birim, self.m.fiyat.sol_usd_hizli())
                imza = d.get("imza")
                # 1 Ara (Neon S6, doğrulandı): gecikme_sn yürütmeden ÖNCE yazılıyor (eşleştirme onu sinyal zamanı için kullanır,
                # anlamı değişmez); build+simulate+onay süresi ayrı alanda: oz.dolum_sn (karar -> zincirde dolum)
                if self._oz.get(s.get("id")) is not None:
                    self._oz[s["id"]]["dolum_sn"] = round(time.time() - now, 2)
            else:
                d = self.m.dolum.spot_alim(sol, token_q, pid, kat=self._solkat(self.birim, self.m.fiyat.sol_usd_hizli()))
                if d.get("basarisiz"):
                    # 2 Kas: gerçekte alımların ~%1,3'ü zincirde düşer (v1: 5/371) -> sim de aynı oranda kaçırır
                    self.m.db.guncelle("pozisyon", pid, {"durum": "iptal", "maliyet": None, "cikis_neden": "alım basarisiz (sim)"})
                    self._karar(s["id"], "basarisiz", "işlem zincirde düştü (sim)")
                    return
                token, maliyet, ucret, kira = d["token"], sol, d["ucret"], d["kira"]
                imza = None
        except Exception as e:  # noqa: BLE001
            tx = self.m.db.one("SELECT id FROM islem WHERE pozisyon_id=? AND tur='tx_alim' ORDER BY id DESC LIMIT 1",
                               (pid,)) if self.gercek else None
            if tx:
                # gönderimden sonra hata: token cüzdana gelmiş olabilir -> iptal değil belirsiz (sahipsiz token kalmasın)
                self.m.db.guncelle("pozisyon", pid, {"durum": "belirsiz", "durum_json": {"tx": tx["id"], **plan}})
                self._karar(s["id"], "belirsiz", str(e)[:80])
                log.warning("spot gerçek alım gönderildikten sonra hata %s: %s (mutabakat bekleniyor)", sembol, e)
                return
            self.m.db.guncelle("pozisyon", pid, {"durum": "iptal", "maliyet": None, "cikis_neden": str(e)[:120]})
            if getattr(e, "kod", None) == "bant":       # gönderilecek teklif bandı aştı: hiçbir şey gönderilmedi
                self.say["atlanan"] += 1
                self._karar(s["id"], "atlandi", "bant_ust")
                log.info("spot gerçek alım gönderilmedi %s: %s", sembol, e)
                return
            self._karar(s["id"], "basarisiz", str(e)[:80])
            log.warning("spot alım hatası %s: %s", sembol, e)
            return
        self._acilis_yaz(pid, s, t, mint, sembol, token, maliyet, ucret, kira, imza, su, fark, token_q, now)
        if self.gercek:
            await self._bakiye_tazele()

    async def _bakiye_tazele(self):
        """Gerçek dolumdan hemen sonra zincir bakiyesi: yoksa kasa 60 sn'ye kadar harcanan SOL'u hem nakitte hem
        pozisyonda sayar (toplam şişer, sonraki işlemin tutarı ve maruziyet tavanı yanlış hesaplanır)."""
        try:
            self.m.kasa.zincir_bakiye["spot"] = await self.m.yurutucu.kasa_bakiye()      # v3: hesap biriminde (USDC / SOL)
        except Exception as e:  # noqa: BLE001
            log.info("işlem sonrası bakiye okunamadı: %s", e)

    def _acilis_yaz(self, pid, s, t, mint, sembol, token, maliyet, ucret, kira, imza, su, fark, token_q, now, gercek=None):
        gercek = self.gercek if gercek is None else gercek
        kural = self._kural.get(s.get("id"))
        oz = self._oz.get(s.get("id")) or {}
        if not oz or not kural:                          # 1 Ara: belirsiz_coz kurtarması -> satırdaki plandan
            try:
                pl = json.loads((self.m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (pid,)) or {}).get("durum_json") or "{}")
            except (ValueError, TypeError):
                pl = {}
            oz = oz or (pl.get("oz") if isinstance(pl.get("oz"), dict) else {}) or {}
            kural = kural or pl.get("kural")
        giris = maliyet * su / token
        kayma = (giris / s["fiyat_usd"] - 1) if s.get("fiyat_usd") else None
        self.m.db.guncelle("pozisyon", pid, dict(durum="acik", giris_fiyat=giris, miktar=token, kalan=token,
                                                 maliyet=maliyet, ucret=ucret, kira=kira, son_fiyat=giris,
                                                 son_fiyat_ts=now, kayma_pct=kayma, durum_json={"oz": oz} if oz else {}))
        self.m.db.ekle("islem", dict(pozisyon_id=pid, ts=now, tur="alim", miktar=token, fiyat=giris, tutar=maliyet,
                                     ucret=ucret, gercek=1 if gercek else 0, imza=imza, neden="kopya",
                                     ham={"teklif_token": token_q, "bant_fark": fark}))
        self._karar(s["id"], "acildi", kural)
        self.say["acilan"] += 1
        self.m.db.olay("acilis", f"{sembol} alındı", taraf="spot", kim=str(t["id"]), onem=2, veri={
            "pozisyon": pid, "trader": ad(t), "sembol": sembol, "mint": mint, "sol": maliyet, "usd": maliyet * su,
            "fiyat": giris, "trader_fiyat": s.get("fiyat_usd"), "bant_fark": fark, "kayma": kayma,
            "gecikme": now - (s.get("ts") or now), "trader_usd": s.get("usd"), "deneme": t["durum"] == "deneme" and not self.havuz(),
            "kaynak": s.get("kaynak"), "gercek": gercek, "ucret": ucret, "kira": kira, "birim": self.birim,
            # 28 Kas: gerçek kasa payı (cep çarpanı / koşucu cebi sabit yüzdesi dahil); önceden kasa_pct × kanıt çarpanı yazılıyordu
            "kasa_pct": self._kasa_payi(maliyet),
            "kural": kural, "risk": (self.m.fiyat.token(mint) or {}).get("risk"),
            "oz": oz})
        ref = getattr(self.m.fiyat, "referans", None)      # 17 Kas: dolum fiyatı sıçrama referansı (ilk okuma bozuksa reddedilir)
        if ref:
            ref(mint, giris, now)
        log.info("SPOT AÇILDI %s %s %.4f %s @ %.3g$ (bant %s)", ad(t), sembol, maliyet, self.birim, giris,
                 f"{fark*100:+.2f}%" if fark is not None else "?")

    def _kasa_payi(self, maliyet: float) -> float:
        try:
            top = float(self.m.kasa.ozet("spot")["toplam"] or 0)
            return round(maliyet / top * 100, 2) if top > 0 else 0.0
        except Exception:  # noqa: BLE001
            return 0.0

    # ------------------------------------------------------------------ çıkışlar
    def _durum(self, p: dict) -> Durum:
        # 10 Kas: 'erken' (kademeli erken kâr alındı) saklanmıyordu: spot.erken_kar_x açılırsa her 10 sn'de kalanın %30'u satılırdı
        return Durum(kalan=(p["kalan"] or 0) / (p["miktar"] or 1), gelen=(p["gelen"] or 0) / (p["maliyet"] or 1),
                     ana=bool(p["ana_para"]), mer=int(p["merdiven"] or 0), zirve=p["zirve"] or 1.0,
                     erken='"erken"' in (p.get("durum_json") or ""))

    def _x(self, p: dict, fiyat_usd: float, su: float) -> float:
        """Giriş fiyatına göre katsayı, pozisyonun hesap biriminde (su: SOL fiyatı; USDC pozisyonunda kullanılmaz)."""
        su = self._bup(p, su)
        return (fiyat_usd / su) / ((p["giris_fiyat"] or fiyat_usd) / (p["sol_usd_acilis"] or su))

    async def izle(self):
        """Fiyat turu (fiyat_dk_sn): açık pozisyonları kurallarla değerlendirir."""
        acik = self.acik()
        if not acik:
            return
        su = await self.m.fiyat.sol_usd()
        fiyatlar = await self.m.fiyat.fiyatlar([p["varlik"] for p in acik], oncelik="ana")
        if ELLE_KAPAT.exists():
            # 30 Eki: kullanıcı isteğiyle bütün açık spot işlemleri normal satış yoluyla (teklif + dolum) kapatılır
            for p in acik:
                await self._sat(p, 1.0, "elle", fiyatlar.get(p["varlik"]) or p["son_fiyat"] or 0.0, su)
            if not [p for p in self.acik() if p["durum"] == "acik"]:
                ELLE_KAPAT.unlink(missing_ok=True)
            return
        K0 = KR.spot_kural(self.m.ayar)
        now = time.time()
        for p in acik:
            # 10 Kas: satır fiyat isteğinden ÖNCE okunmuştu; istek sürerken gelen ayna satış bayat kalan/gelen ile değerlendirilmesin
            p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
            if not p or p["durum"] != "acik":
                continue
            px = fiyatlar.get(p["varlik"])
            if '"ayna_bekleyen"' in (p["durum_json"] or ""):
                p = await self._ayna_tekrar(p, px or p["son_fiyat"] or 0.0, su)
                if not p:
                    continue
            if not px:
                if now - (p["son_fiyat_ts"] or p["acilis_ts"]) > 6 * 3600:
                    await self._sat(p, 1.0, "fiyat_yok", 0.0, su)
                continue
            x = self._x(p, px, su)
            D = self._durum(p)
            _dj = p["durum_json"] or ""
            K = KR.spot_kural_cep(K0, "kosucu" if '"cep": "kosucu"' in _dj else None)   # cebin çıkış kuralı (29 Kas: seçim cebi ÇEKİRDEK kuralla çıkar)
            # 17 Kas: ilk merdiven basamağı satılmadan (mer 0) zirve o basamağın üstünde olamaz: basamak her zaman satış
            # teklifiyle teyit edilip satılır. Böyle bir zirve teyitsiz (bozuk) okumadan kalmıştır (HYPE x4905) -> sıfırlanır;
            # yoksa ana para alınınca "zirveden −%30" ilk okumada kalanın hepsini satardı.
            if D.mer == 0 and K.merdiven and D.zirve >= K.merdiven[0][0]:
                log.warning("spot %s: teyitsiz zirve x%.3f sıfırlandı (merdiven satılmamış, şimdiki okuma x%.3f)",
                            p["sembol"], D.zirve, x)
                D.zirve = 1.0
                self.m.db.guncelle("pozisyon", p["id"], {"zirve": 1.0})
                p["zirve"] = 1.0
            zirve0 = D.zirve
            eylem = KR.spot_adim(D, x, (now - p["acilis_ts"]) / 3600, K)
            x_durum, px_durum, tetik = x, px, bool(eylem)
            if not eylem:
                self.__dict__.setdefault("_teyitsiz", {}).pop(p["id"], None)      # tetik yok: teyitsiz sayaç sıfır
            if eylem:
                # 24 Eki: karar tek fiyat okumasına dayanıyordu; ince tokenlarda Jupiter/DexScreener okumaları dakika içinde
                # ±%5–15 oynuyor (CARDS: tek düşük okuma 0,3004 $, o dakikanın geri kalanı ~0,313 $) -> 4 sa süreli stop
                # x 0,936'da tetiklendi, satış 0,3178 $'dan doldu (gerçek x ~0,99, kural tetiklenmemeliydi). Artık kural
                # tetiklenince satılabilir fiyat (Jupiter satış teklifi) ile yeniden değerlendirilir; teklif yoksa okuma geçerli.
                # 17 Kas: teklif okumayı yalanlarsa pozisyon durumu (son_x, zirve, dip) da teklifle yazılır, bozuk okumayla değil.
                xq = await self._teklif_x(p)
                # 23 Kas (Neon denetimi, doğrulandı): teklif alınamazsa (ağ hatası) kural TEK okumayla gerçek satış yapıyordu. Artık
                # teklifsiz tetik en az iki ardışık turda görülmeli (bozuk tek okuma + teklif hatası çakışması satış yaptırmasın);
                # ilk turda pozisyon durumu (son_x, zirve, dip) da bu okumayla yazılmaz.
                # (Neon tur 4: sayaç hızlı döngüyle paylaşılıyordu, 2 sn içinde 'ikinci tur' sayılıyordu -> ZAMAN şartı: ilk
                # teklifsiz tetikten en az TEYITSIZ_SN sonra hâlâ tetikliyse satılır; tetik kalkınca sıfırlanır.)
                ty = self.__dict__.setdefault("_teyitsiz", {})
                if xq is None:
                    ilk_t = ty.setdefault(p["id"], now)
                    if now - ilk_t < TEYITSIZ_SN:
                        log.info("spot %s: kural okuma x%.3f ile tetiklendi ama satış teklifi alınamadı -> teyit beklenir",
                                 p["sembol"], x)
                        eylem = []
                        x_durum, px_durum = (p["son_x"] or x), (p["son_fiyat"] or px)
                else:
                    ty.pop(p["id"], None)
                if xq is not None:
                    eylem = KR.spot_adim(self._durum(p), xq, (now - p["acilis_ts"]) / 3600, K)
                    if not eylem:
                        log.info("spot %s: kural okuma x%.3f ile tetiklendi, satış teklifi x%.3f ile tetiklenmedi -> satış yok",
                                 p["sembol"], x, xq)
                        x_durum, px_durum = xq, px * xq / x if x else px
            ek = {"son_fiyat": px_durum, "son_fiyat_ts": now, "son_x": x_durum, "zirve": max(zirve0, x_durum),
                  "dip": min(p["dip"] or 1.0, x_durum)}
            self.m.db.guncelle("pozisyon", p["id"], ek)
            p.update(ek)
            if x_durum <= self.m.ayar.get("spot.hizli_esik"):
                self._hizli.add(p["id"])
            else:
                self._hizli.discard(p["id"])
            if not tetik and self.m.ayar.get("spot.hacim_bosalma", False):
                yas_saat = (now - p["acilis_ts"]) / 3600
                if yas_saat >= float(self.m.ayar.get("spot.hacim_bosalma_saat") or 1.5) and x <= float(self.m.ayar.get("spot.hacim_bosalma_x") or 0.98):
                    b = self.m.fiyat.bilgi.get(p["varlik"]) or {}
                    tx5 = int(b.get("al5") or 0) + int(b.get("sat5") or 0)
                    if b and tx5 <= int(self.m.ayar.get("spot.hacim_bosalma_tx5") or 2):
                        log.info("spot %s: hacim boşalması tespit edildi (yaş %.1f sa, x%.3f, 5dk tx: %d) -> erken çıkış",
                                 p["sembol"], yas_saat, x, tx5)
                        eylem = [("hacim_bosaldi", 1.0, px)]
            for tur, oran, _ in eylem:
                p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
                if not p or p["durum"] != "acik":
                    break
                await self._sat(p, oran, tur, px, su)

    async def _teklif_x(self, p: dict) -> float | None:
        """Pozisyonun kalanının satış teklifinden x (SOL bazında, giriş fiyatına göre; fiyat etkisi dahil). Olmazsa None."""
        try:
            kalan = p["kalan"] or 0
            if kalan <= 0 or not p["giris_fiyat"]:
                return None
            ond, _ = await self.m.fiyat.ondalik(p["varlik"])
            kmint, kond = self._kote(p.get("birim"))
            q = await self.m.jup.teklif(p["varlik"], kmint, int(kalan * 10 ** ond), int(self.m.ayar.get("spot.satis_kayma_bps")))
            sol = int(q["outAmount"]) / kond
            return (sol / kalan) / (p["giris_fiyat"] / (p["sol_usd_acilis"] or self._bup(p, self.m.fiyat.sol_usd_hizli())))
        except Exception as e:  # noqa: BLE001
            log.info("çıkış teyit teklifi alınamadı %s: %s", p.get("sembol"), str(e)[:80])
            return None

    async def hizli(self):
        """Stopa yakın pozisyonlar için sık kontrol — hepsi TEK toplu fiyat isteğiyle (Jupiter sınırı)."""
        if not self._hizli:
            return
        ps = [p for pid in list(self._hizli)
              if (p := self.m.db.one("SELECT * FROM pozisyon WHERE id=? AND durum='acik'", (pid,)))]
        self._hizli = {p["id"] for p in ps}
        if not ps:
            return
        fy = await self.m.fiyat.fiyatlar(list({p["varlik"] for p in ps}), oncelik="ana")
        su = self.m.fiyat.sol_usd_hizli()
        esik = 1 - self.m.ayar.get("spot.stop_pct") / 100
        for p in ps:
            px = fy.get(p["varlik"])
            if px and self._x(p, px, su) <= esik:
                xq = await self._teklif_x(p)              # tek okuma sıçraması stop'u tetiklemesin (izle ile aynı teyit)
                if xq is not None and xq > esik:
                    log.info("spot %s: stop okumayla tetiklendi, satış teklifi x%.3f -> satış yok", p["sembol"], xq)
                    continue
                ty = self.__dict__.setdefault("_teyitsiz", {})
                if xq is None:                            # 23 Kas: teklifsiz stop, ilk tetikten TEYITSIZ_SN sonra hâlâ sürüyorsa
                    if time.time() - ty.setdefault(p["id"], time.time()) < TEYITSIZ_SN:
                        continue
                else:
                    ty.pop(p["id"], None)
                # 24 Kas (dış göz / Neon, doğrulandı): bu satır 23 Kas düzeltmesinde yanlışlıkla aşağıdaki 'elif' dalına girmişti —
                # hızlı listedeki (x ≤ hizli_esik) pozisyon stop eşiğinin ÜSTÜNDEYKEN 'stop' diye satılıyor, eşiğin altında ise
                # hızlı döngü hiç satmıyordu (yavaş izle döngüsü satıyordu). 23 Kas 23:10 – 24 Kas arası canlıydı.
                await self._sat(p, 1.0, "stop", px, su)
            elif px:
                self.__dict__.setdefault("_teyitsiz", {}).pop(p["id"], None)      # fiyat eşiğin üstüne döndü: sayaç sıfır

    async def belirsiz_coz(self):
        """Sonucu belirsiz kalan gerçek alım/satımları, mutabakatın zincirden okuduğu sonuçla uygular.
        24 Eki: çökme/yeniden başlatma sırasında yarım kalanlar da: 'aciliyor' satır (alım gönderildiyse belirsiz'e,
        hiç gönderilmediyse iptal'e) ve işlem numarası yazılamamış bekleyen satış (pozisyonun son tx_satim kaydı)."""
        now = time.time()
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND"
                             " ((durum='aciliyor' AND acilis_ts<?) OR (gercek=1 AND (durum='belirsiz' OR"
                             " (durum='acik' AND durum_json LIKE '%bekleyen_satis%'))))", (now - YARIM_SN,)):
            dj = json.loads(p["durum_json"] or "{}")
            if p["durum"] == "aciliyor":
                tx = self.m.db.one("SELECT id FROM islem WHERE pozisyon_id=? AND tur='tx_alim' ORDER BY id DESC LIMIT 1",
                                   (p["id"],)) if p["gercek"] else None
                if tx and tx["id"] in self.m.yurutucu.ucusta:
                    continue
                if tx:
                    self.m.db.guncelle("pozisyon", p["id"], {"durum": "belirsiz", "durum_json": {**dj, "tx": tx["id"]}})
                    log.warning("yarım kalmış gerçek alım belirsiz'e alındı (#%d %s)", p["id"], p["sembol"])
                else:
                    self.m.db.guncelle("pozisyon", p["id"], {"durum": "iptal", "maliyet": None,
                                                             "cikis_neden": "yarım kaldı (gönderilmedi)"})
                continue
            if p["durum"] == "belirsiz":
                tx = self.m.db.one("SELECT * FROM islem WHERE id=?", (dj.get("tx"),))
                if not tx or tx["durum"] in ("gonderiliyor", "belirsiz"):
                    continue
                if tx["durum"] != "tamam":
                    self.m.db.guncelle("pozisyon", p["id"], {"durum": "iptal", "maliyet": None,
                                                             "cikis_neden": f"alım {tx['durum']}"})
                    continue
                d = json.loads(tx["ham"] or "{}").get("sonuc") or {}
                if not d.get("miktar"):
                    self._dolum_uyar(p, dj)
                    continue
                token, maliyet, ucret, kira = _gercek_alim(d, dj.get("sol") or 0, p.get("birim") or "SOL",
                                                           self.m.fiyat.sol_usd_hizli())
                s = self.m.db.one("SELECT * FROM sinyal WHERE id=?", (p["sinyal_id"],)) or {}
                t = self.m.kayit.get(p["trader_id"]) or {"id": p["trader_id"], "durum": "oda"}
                self._acilis_yaz(p["id"], s, t, p["varlik"], p["sembol"], token, maliyet, ucret, kira, tx["imza"],
                                 dj.get("su") or self.m.fiyat.sol_usd_hizli(), dj.get("fark"), dj.get("teklif"), now,
                                 gercek=True)
                self.m.db.olay("sistem", f"Belirsiz alım onaylandı, pozisyon açıldı · {p['sembol']}", "spot", onem=2)
                await self._bakiye_tazele()
                continue
            b = dj.get("bekleyen_satis") or {}
            if not b.get("tx"):
                if now - float(b.get("ts") or 0) < YARIM_SN or self._kilit(p["varlik"]).locked():
                    continue                       # satış şu an sürüyor
                tx = self.m.db.one("SELECT id FROM islem WHERE pozisyon_id=? AND tur='tx_satim' AND ts>=?"
                                   " ORDER BY id DESC LIMIT 1", (p["id"], float(b.get("ts") or 0) - 1))
                if tx:
                    b["tx"] = tx["id"]
                    self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {**dj, "bekleyen_satis": b}})
                else:                              # satış hiç gönderilmemiş: kurallar yeniden denesin
                    dj.pop("bekleyen_satis", None)
                    self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                    continue
            tx = self.m.db.one("SELECT * FROM islem WHERE id=?", (b.get("tx"),))
            if not tx or tx["durum"] in ("gonderiliyor", "belirsiz") or tx["id"] in self.m.yurutucu.ucusta:
                continue
            d = json.loads(tx["ham"] or "{}").get("sonuc") or {}
            if tx["durum"] == "tamam" and not d.get("miktar"):
                self._dolum_uyar(p, dj)            # dolum okunamadı: sıfır gelirle kapatma, elle bakılmalı
                continue
            dj.pop("bekleyen_satis", None)
            self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
            if tx["durum"] == "tamam":
                p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
                gelen, ucret = _gercek_satis(d, p.get("birim") or "SOL", self.m.fiyat.sol_usd_hizli())
                self._satis_yaz(p, d["miktar"], gelen, ucret, b.get("neden"), self._bup(p, self.m.fiyat.sol_usd_hizli()), tx["imza"],
                                b.get("sinyal"), bool(b.get("son")) or (d.get("kalan") or 0) <= 0, p["son_fiyat"], True)
                await self._bakiye_tazele()

    def _dolum_uyar(self, p: dict, dj: dict):
        """Onaylı işlemin dolumu okunamadı: pozisyon kendiliğinden çözülmez -> bir kez önemli uyarı."""
        if dj.get("dolum_uyari"):
            return
        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {**dj, "dolum_uyari": time.time()}})
        self.m.db.olay("uyari", f"{p['sembol']}: gerçek işlem onaylandı ama dolumu okunamadı, pozisyon bekletiliyor "
                                "(cüzdan elle kontrol edilmeli)", taraf="spot", onem=3)

    async def _ayna(self, s: dict, t: dict):
        """Trader sattı -> aynı trader'dan açtığımız açık pozisyonlarda aynı oranda sat."""
        K = KR.spot_kural(self.m.ayar)
        if not K.ayna:
            return
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik'"
                             " AND trader_id=? AND varlik=?", (t["id"], s["varlik"])):
            # 10 Kas: geç teslim edilen, pozisyonun alımından ÖNCE yapılmış satış bu pozisyonun satışı değildir (#174032:
            # alımdan 113 sn önceki satış 41 sn sonra gelip pozisyonu 'trader sattı' diye kapatmıştı)
            if s.get("ts") and s["ts"] < p["acilis_ts"] - (p["gecikme_sn"] or 0) - 1:
                log.info("ayna: %s satışı pozisyonun alımından önce (#%d), yok sayıldı", p["sembol"], p["id"])
                continue
            oran = s.get("oran")
            if oran is None:
                oran = 1.0 if (json.loads(p["durum_json"] or "{}").get("akis_satis", 0) >= 1) else 0.5
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {
                    **json.loads(p["durum_json"] or "{}"), "akis_satis": 1}})
            o = 1.0 if oran >= K.tam_satis else oran
            su = await self.m.fiyat.sol_usd()
            px = s.get("fiyat_usd") or p["son_fiyat"]
            # 10 Kas: toz ayna satışı (138 kısmi ayna satışının 27'si < 0,002 SOL): gerçekte işlem ücreti tutarı yer -> atlanır,
            # trader'ın sonraki satışında (ya da tam çıkışında) birlikte satılır
            bup = self._bup(p, su)
            if o < 0.999 and (p["kalan"] or 0) * o * (px or 0) / (bup or 1) < \
                    float(self.m.ayar.get("spot.min_ayna_sol") or 0) * self._solkat(p.get("birim") or "SOL", su):
                continue
            neden = "trader_satti" if o >= 0.999 else "ayna"
            await self._sat(p, o, neden, px, su, sinyal_id=s["id"])
            # satış gerçekleşmediyse (teklif alınamadı, gerçek işlem düştü/süresi doldu) iz bırakılır: izle() her turda yeniden dener.
            # Önceden başarısız ayna satışı hiç yinelenmiyordu; trader çıkmışken pozisyon kural tetiklenene dek elde kalıyordu.
            q = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
            if q and q["durum"] == "acik" and (q["kalan"] or 0) >= (p["kalan"] or 0) * (1 - 1e-9):
                dj = json.loads(q["durum_json"] or "{}")
                if not dj.get("bekleyen_satis"):        # sonucu belirsiz gerçek satış uçuştaysa belirsiz_coz çözer
                    dj["ayna_bekleyen"] = {"oran": o, "neden": neden, "sinyal": s["id"], "ts": time.time()}
                    self.m.db.guncelle("pozisyon", q["id"], {"durum_json": dj})

    async def _ayna_tekrar(self, p: dict, px: float, su: float) -> dict | None:
        """Gerçekleşmemiş ayna satışını yeniden dener (izle, her tur). Döner: güncel pozisyon (hâlâ açıksa) ya da None.
        AYNA_TEKRAR_SN'den eski iz bırakılır: tam çıkışı bakiye mutabakatı, fiyatı kurallar zaten izler."""
        dj = json.loads(p["durum_json"] or "{}")
        ab = dj.get("ayna_bekleyen") or {}
        if dj.get("bekleyen_satis"):
            return p
        if time.time() - float(ab.get("ts") or 0) <= AYNA_TEKRAR_SN:
            await self._sat(p, float(ab.get("oran") or 1.0), ab.get("neden") or "ayna", px, su, sinyal_id=ab.get("sinyal"))
            q = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
            if not q or q["durum"] != "acik":
                return None
            if (q["kalan"] or 0) >= (p["kalan"] or 0) * (1 - 1e-9):
                return q                                 # yine olmadı: iz kalır, sonraki tur
            p = q
        dj = json.loads(p["durum_json"] or "{}")
        dj.pop("ayna_bekleyen", None)
        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
        return self.m.db.one("SELECT * FROM pozisyon WHERE id=? AND durum='acik'", (p["id"],))

    async def _trader_bakiyeler(self, ciftler: list[tuple[str, str]]) -> dict[tuple[str, str], float]:
        """[(cüzdan, mint)] -> {(cüzdan, mint): bakiye}. Trader'ın iki token programındaki ATA'sı getMultipleAccounts ile
        (rpc2'ye gider, 100'lük toplu) okunur; hesap yoksa 0. Okunamayan çift sonuçta yer almaz."""
        from ..zincir import TOKEN, TOKEN_2022
        from ..zincir.ayristir import ata_adresi
        adres = []
        for w, mint in ciftler:
            try:
                adres += [((w, mint), ata_adresi(w, mint, TOKEN)), ((w, mint), ata_adresi(w, mint, TOKEN_2022))]
            except Exception:  # noqa: BLE001
                continue
        out: dict = {}
        for i in range(0, len(adres), 100):
            parca = adres[i:i + 100]
            try:
                r = await self.m.rpc.call("getMultipleAccounts", [[x[1] for x in parca], {"encoding": "jsonParsed"}])
            except Exception:  # noqa: BLE001
                continue
            vals = (r or {}).get("value") if isinstance(r, dict) else None
            if not isinstance(vals, list) or len(vals) != len(parca):
                continue
            for (k, _), v in zip(parca, vals):
                miktar = 0.0
                if v:
                    try:
                        miktar = float(v["data"]["parsed"]["info"]["tokenAmount"]["uiAmount"] or 0)
                    except (KeyError, TypeError, ValueError):
                        miktar = 0.0
                out[k] = out.get(k, 0.0) + miktar
        return out

    async def bakiye_mutabakat(self):
        """Güvenlik ağı: açık pozisyonun (ana her turda, lab 30 dk'da bir) trader'ı o tokeni artık tutmuyorsa
        (art arda 2 okuma, pozisyon 5 dk+) satışı kaçırmışız demektir -> ayna tam satış."""
        now = time.time()
        bak = []
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter IN ('ana','lab') AND durum='acik'"
                             " AND acilis_ts<? ORDER BY defter", (now - 300,)):
            t = self.m.kayit.get(p["trader_id"])
            if not t or not t.get("cuzdan"):
                continue
            dj = json.loads(p["durum_json"] or "{}")
            if p["defter"] == "lab" and now - float(dj.get("bk_ts") or 0) < 1800 and not dj.get("bakiye0"):
                continue
            bak.append((p, t))
        if not bak:
            return
        bakiye = await self._trader_bakiyeler(list({(t["cuzdan"], p["varlik"]) for p, t in bak}))
        for p, t in bak:
            miktar = bakiye.get((t["cuzdan"], p["varlik"]))
            if miktar is None:
                continue
            dj = json.loads((self.m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p["id"],)) or {})
                            .get("durum_json") or "{}")
            dj["bk_ts"] = now
            if miktar > 0:
                dj.pop("bakiye0", None)
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            if not dj.get("bakiye0"):
                dj["bakiye0"] = now
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
            log.info("bakiye mutabakatı (%s): %s %s tokenı artık tutmuyor -> ayna satış (#%d)", p["defter"], ad(t),
                     kisa(p["varlik"]), p["id"])
            if p["defter"] == "lab":
                # 25 Eki: kaçan satışın yerine geçen bu kapanış ölçüm değil tahmindir (15-30 dk sonra, o anki fiyat) ->
                # lab sonucu ':kayip:gec' ile puan/oda testinden çıkar (bugün 616 gölge ort +%10,8 vs canlı −%2,2)
                self.m.spot_lab._ayna({"varlik": p["varlik"], "oran": 1.0, "fiyat_usd": None, "kayip": True}, t)
                continue
            self.m.db.olay("uyari", f"{ad(t)} · {p['sembol'] or kisa(p['varlik'])}: trader'ın satışı kaçmış (bakiyesi 0), "
                                    "pozisyon trader'la eşitlendi", taraf="spot", kim=str(t["id"]), onem=1)
            su = await self.m.fiyat.sol_usd()
            await self._sat(p, 1.0, "trader_satti", p["son_fiyat"], su)

    async def _sat(self, p: dict, oran: float, neden: str, px_usd: float, su: float, sinyal_id: int | None = None):
        """su: SOL fiyatı ($). İçeride pozisyonun hesap biriminin $ fiyatına çevrilir (USDC pozisyonunda 1,0)."""
        async with self._kilit(p["varlik"]):
            p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
            if not p or p["durum"] != "acik" or (p["kalan"] or 0) <= 0:
                return
            sol_fiyat = su or self.m.fiyat.sol_usd_hizli()
            su = self._bup(p, sol_fiyat)
            kmint, kond = self._kote(p.get("birim"))
            dj = json.loads(p["durum_json"] or "{}")
            if dj.get("bekleyen_satis"):
                # 24 Eki: sonucu belirsiz satış varken yeniden satılmaz (ilk satış zincire girdiyse ikincisi token_yok ->
                # pozisyon 0 gelirle 'cuzdanda_yok' kapanıyor, trader'a sahte −%100 yazılıyordu); belirsiz_coz çözer
                return
            if dj.get("token_yok_ts") and time.time() - float(dj.get("token_yok_son") or 0) < 60:
                return                                  # cüzdanda token görünmüyor: dakikada bir yeniden bakılır (her tur değil)
            oran = min(1.0, max(0.0, oran))
            miktar = p["kalan"] if oran >= 0.999 else p["kalan"] * oran
            son = oran >= 0.999 or (p["kalan"] - miktar) <= p["miktar"] * 1e-6
            ond, _ = await self.m.fiyat.ondalik(p["varlik"])
            imza = None
            gercek = bool(p["gercek"])
            hata_n = int(dj.get("satis_hata_n") or 0)
            if gercek and hata_n and time.time() - float(dj.get("satis_hata_ts") or 0) < min(120.0, 10.0 * 2 ** (hata_n - 1)):
                return              # 11 Kas: başarısız gerçek satıştan sonra bekleme 10 -> 20 -> 40 -> … en çok 120 sn
            try:
                if gercek:
                    # gönderimden ÖNCE iz bırakılır: süreç ortada ölürse belirsiz_coz bu satışın tx'ini bulup uygular
                    b = {"tx": None, "ts": time.time(), "neden": neden, "son": son, "sinyal": sinyal_id}
                    self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {**dj, "bekleyen_satis": b}})
                    try:
                        r = await self.m.yurutucu.satim(p["varlik"], None if son else miktar,
                                                        miktar * (px_usd or 0) / (su or 1), p["id"],
                                                        kat=2.0 if neden in ("stop", "trader_satti") else 1.0,
                                                        birim=p.get("birim") or "SOL",
                                                        kayma_bps=_cikis_kayma(self.m.ayar, hata_n) if son else None)
                    except BaseException:
                        # iptal (yeniden başlatma) ya da gönderim sonrası hata: tx zincire gitmiş olabilir -> iz korunur,
                        # belirsiz_coz sonucu uygular; hiç gönderilmediyse iz silinir
                        tx = self.m.db.one("SELECT id FROM islem WHERE pozisyon_id=? AND tur='tx_satim' AND ts>=?"
                                           " ORDER BY id DESC LIMIT 1", (p["id"], b["ts"] - 1))
                        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {
                            **dj, "bekleyen_satis": {**b, "tx": tx["id"]}} if tx else dj})
                        raise
                    if r["durum"] == "belirsiz":
                        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {
                            **dj, "bekleyen_satis": {**b, "tx": r.get("islem_id")}}})
                        self.m.db.olay("uyari", f"Gerçek satış sonucu belirsiz · {p['sembol']} · mutabakat bekleniyor",
                                       taraf="spot", onem=3)
                        return
                    if r["durum"] != "tamam":
                        # 12 Kas: sonuç kesin (başarısız / süresi doldu) -> gönderim öncesi yazılan bekleyen_satis izi silinir.
                        # Önceden iz kalıyor, _sat her turda erken dönüyor, stop ve ayna satış belirsiz_coz'a dek (~3 dk) uygulanmıyordu.
                        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                        self._satis_hatasi(p, dj, f"Gerçek satış {r['durum']}")
                        return
                    dj.pop("satis_hata_n", None)
                    dj.pop("satis_hata_ts", None)
                    self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                    d = r["sonuc"]
                    (gelen, ucret), miktar = _gercek_satis(d, p.get("birim") or "SOL", sol_fiyat), d["miktar"]
                    # 10 Kas: kısmi diye gönderilen satış kalanın tamamını sattıysa (yuvarlama, cüzdandaki gerçek miktar)
                    # pozisyon kalan=0 ile sonsuza dek 'açık' kalıyordu
                    son = son or (p["kalan"] - miktar) <= p["miktar"] * 1e-6
                    imza = d.get("imza")
                else:
                    try:
                        q = await self.m.jup.teklif(p["varlik"], kmint, int(miktar * 10 ** ond),
                                                    int(self.m.ayar.get("spot.satis_kayma_bps")))
                        d = self.m.dolum.spot_satim(int(q["outAmount"]) / kond, (p["id"], p["kalan"]), son, neden,
                                                    kat=self._solkat(p.get("birim") or "SOL", sol_fiyat))
                    except Exception as e:  # noqa: BLE001
                        # 24 Eki: istek sınırı / ağ hatası geçicidir -> bu tur satılmaz, sonraki tur yeniden denenir.
                        # 10 Kas: teklif yokken orta fiyattan "satılmış sayma" yolu kaldırıldı (gerçekte teklifsiz satış yok;
                        # rota yokken fiyat akışı son fiyatı gösteren rug −%30 görünüyordu, gerçekte −%100). Rota ROTA_YOK_SN
                        # boyunca hiç yoksa pozisyon sıfır gelirle 'satilamaz' kapanır (sim ve gerçek aynı).
                        if not _rota_yok(e):
                            log.info("sim satış teklifi alınamadı (%s), sonra denenecek: %s", p["sembol"], e)
                            return
                        if not self._rota_yok_doldu(p, dj):
                            return
                        d, neden, son, miktar = {"sol": 0.0, "ucret": 0.0}, "satilamaz", True, p["kalan"]
                    gelen, ucret = d["sol"], d["ucret"]
                if neden != "satilamaz" and any([dj.pop(k, None) for k in ("rota_yok_ts", "token_yok_ts", "token_yok_son")]):
                    self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})      # rota / token geri geldi: sayaç sıfırlanır
            except Exception as e:  # noqa: BLE001
                if getattr(e, "kod", None) == "token_yok" and gercek:
                    # 10 Kas: 4–6 sn içindeki üç boş bakiye okuması pozisyonu SIFIR gelirle kapatıyordu; alımdan saniyeler sonra
                    # geride kalan bir RPC tokenı henüz göstermiyorsa token cüzdanda sahipsiz kalırdı. Artık boş okuma
                    # TOKEN_YOK_SN boyunca sürmeli (dakikada en çok bir deneme); ilk görüldüğünde uyarı gider.
                    now = time.time()
                    ilk = float(dj.get("token_yok_ts") or 0)
                    if not ilk:
                        dj["token_yok_ts"] = dj["token_yok_son"] = now
                        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                        self.m.db.olay("uyari", f"{p['sembol']}: satışta cüzdanda token görünmüyor; {TOKEN_YOK_SN // 60} dk boyunca "
                                                "böyle kalırsa pozisyon kapatılacak", taraf="spot", onem=3)
                        return
                    if now - ilk < TOKEN_YOK_SN:
                        dj["token_yok_son"] = now
                        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                        return
                    self._satis_yaz(p, p["kalan"], 0.0, 0.0, "cuzdanda_yok", su, None, sinyal_id, True, px_usd, gercek)
                    self.m.db.olay("uyari", f"{p['sembol']}: cüzdanda token kalmamış, pozisyon kapatıldı", taraf="spot",
                                   onem=3)
                    return
                if gercek and _rota_yok(e) and self._rota_yok_doldu(p, dj):
                    self._satis_yaz(p, p["kalan"], 0.0, 0.0, "satilamaz", su, None, sinyal_id, True, px_usd, gercek)
                    self.m.db.olay("uyari", f"{p['sembol']}: {ROTA_YOK_SN // 60} dk'dır satış rotası yok, pozisyon sıfır gelirle "
                                            "kapatıldı (token cüzdanda duruyor; elle kontrol edilmeli)", taraf="spot", onem=3)
                    return
                log.warning("spot satış hatası %s: %s", p["sembol"], e)
                if gercek:
                    self._satis_hatasi(p, dj, f"Gerçek satış hatası ({str(e)[:80]})", sessiz=True)
                return
            self._satis_yaz(p, miktar, gelen, ucret, neden, su, imza, sinyal_id, son, px_usd, gercek, oran)
            if gercek:
                await self._bakiye_tazele()

    def _satis_hatasi(self, p: dict, dj: dict, metin: str, sessiz: bool = False):
        """11 Kas: başarısız gerçek satış sayılır (üstel bekleme + çıkışta genişleyen kayma). Önceden her 3–10 sn'de yeniden
        deneniyor, her denemede öncelik ücreti yanıyor ve her seferinde Telegram uyarısı gidiyordu. Uyarı 1., 3., 6. ve sonra
        her 10. denemede; 6. denemede 'elle bak' çağrısı."""
        # güncel hali okunur: gönderim sonrası hata yolunda bekleyen_satis izi (tx no) az önce yazıldı; eski dj ile üzerine
        # yazılırsa iz silinir ve token ikinci kez satılmaya çalışılır (24 Eki hatası)
        gn = json.loads((self.m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p["id"],)) or {}).get("durum_json")
                        or "{}")
        n = int(gn.get("satis_hata_n") or 0) + 1
        gn["satis_hata_n"], gn["satis_hata_ts"] = n, time.time()
        dj["satis_hata_n"], dj["satis_hata_ts"] = n, gn["satis_hata_ts"]
        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": gn})
        if sessiz and n not in (3, 6) and n % 10:
            return
        if n in (1, 3) or n % 10 == 0:
            self.m.db.olay("uyari", f"{metin} · {p['sembol']} · {n}. deneme, tekrar denenecek (kayma %"
                                    f"{_cikis_kayma(self.m.ayar, n) / 100:.0f})", taraf="spot", onem=3)
        elif n == 6:
            self.m.db.olay("uyari", f"{p['sembol']}: 6 denemedir satılamıyor. Bot denemeye devam ediyor; cüzdanı ve tokenı "
                                    "elle kontrol edin (Jupiter / Phantom).", taraf="spot", onem=3)

    def _rota_yok_doldu(self, p: dict, dj: dict) -> bool:
        """Satış rotası yok: ilk görülme zamanı pozisyona yazılır; ROTA_YOK_SN boyunca sürdüyse True (sıfır gelirle kapat)."""
        now = time.time()
        ilk = float(dj.get("rota_yok_ts") or 0)
        if not ilk:
            dj["rota_yok_ts"] = now
            self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
            log.warning("spot %s: satış rotası yok; %d dk sürerse pozisyon sıfır gelirle kapatılacak", p["sembol"], ROTA_YOK_SN // 60)
            return False
        return now - ilk >= ROTA_YOK_SN

    def _satis_yaz(self, p, miktar, gelen, ucret, neden, su, imza, sinyal_id, son, px_usd, gercek, oran=1.0):
        """Satışı defterlere işler (sim dolumu, gerçek dolum ya da mutabakatla sonradan onaylanan dolum)."""
        neden = neden or "satis"
        if p:
            now = time.time()
            kalan = 0.0 if son else p["kalan"] - miktar
            ek = {"kalan": kalan, "gelen": (p["gelen"] or 0) + gelen, "ucret": (p["ucret"] or 0) + ucret}
            if neden == "ana_para":
                ek["ana_para"] = 1
            if neden == "erken_kar":
                ek["durum_json"] = {**json.loads((self.m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p["id"],)) or {})
                                                 .get("durum_json") or "{}"), "erken": 1}
            if neden.startswith("kar_"):
                ek["merdiven"] = (p["merdiven"] or 0) + 1
            fiyat = gelen * su / miktar if miktar else px_usd
            self.m.db.ekle("islem", dict(pozisyon_id=p["id"], ts=now, tur="satim", miktar=miktar, fiyat=fiyat,
                                         tutar=gelen, ucret=ucret, gercek=1 if gercek else 0, imza=imza,
                                         neden=neden, ham={"sinyal": sinyal_id}))
            if son:
                net = ek["gelen"] - (p["maliyet"] or 0) - ek["ucret"]
                ek.update(durum="kapali", kapanis_ts=now, pnl=net, sonuc_pct=net / (p["maliyet"] or 1),
                          cikis_neden=neden, sol_usd_kapanis=su)
                if bool(p.get("gercek")) == self.gercek:      # 27 Kas: sim kapanışı gerçek girişi beklemeye almasın
                    self.cikis_ts[p["varlik"]] = now
                self._hizli.discard(p["id"])
                self.say["kapanan"] += 1
            self.m.db.guncelle("pozisyon", p["id"], ek)
            t = self.m.kayit.get(p["trader_id"])
            pp = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
            veri = {"h": MH.spot_islem(self.m, pp, su) if pp else None, "pozisyon": p["id"], "trader": ad(t), "sembol": p["sembol"], "mint": p["varlik"], "neden": neden,
                    "oran": oran, "gelen_sol": gelen, "gelen_usd": gelen * su, "fiyat": fiyat, "x": p.get("son_x"),
                    "birim": p.get("birim") or "SOL",
                    "gercek": gercek, "sure": now - p["acilis_ts"]}
            if son:
                veri.update(pnl_sol=ek["pnl"], pnl_usd=ek["pnl"] * su, sonuc=ek["sonuc_pct"],
                            maliyet_sol=p["maliyet"], toplam_gelen=ek["gelen"], kira=p["kira"])
                self.m.db.olay("kapanis", f"{p['sembol']} kapandı", taraf="spot", kim=str(p["trader_id"]), veri=veri, onem=2)
                self.m.kadro_sonuc("spot", p["trader_id"], ek["sonuc_pct"])
            else:
                self.m.db.olay("kismi", f"{p['sembol']} kısmi satış", taraf="spot", kim=str(p["trader_id"]), veri=veri,
                               onem=2)
            log.info("SPOT %s %s %s oran %.2f -> %.4f %s", "KAPANDI" if son else "KISMİ", p["sembol"], neden, oran, gelen,
                     p.get("birim") or "SOL")
