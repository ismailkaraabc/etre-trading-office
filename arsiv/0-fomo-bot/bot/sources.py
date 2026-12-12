"""fomoapi.io WebSocket alert akışı (otomatik yeniden bağlanma ile)."""
from __future__ import annotations

import asyncio
import json
import logging

log = logging.getLogger("source")

# Sunucunun gönderebileceği standart kapanış kodlarının kısa Türkçe açıklaması
_CLOSE_CODES = {
    1000: "normal kapanış",
    1001: "sunucu kapanıyor/yeniden başlıyor",
    1006: "anormal kapanış",
    1008: "kural ihlali (anahtar/plan uygun değil)",
    1009: "mesaj çok büyük",
    1011: "sunucu iç hatası",
    1012: "sunucu yeniden başlatılıyor",
    1013: "sunucu yoğun, sonra tekrar dene",
}


def describe_close(e) -> str | None:
    """WebSocket kopmasının NEDENİNİ okunur hale getirir (sadece ConnectionClosed* hataları için).

    Üç durum var:
      - sunucu bir kapanış kodu gönderdi   -> kopmayı sunucu başlattı
      - biz kapattık (ör. ping zaman aşımı) -> sunucudan 20 sn yanıt gelmedi (ağ gecikmesi ya da sunucu yoğun)
      - hiç kapanış mesajı yok              -> bağlantı aniden kesildi (genelde ağ/Wi-Fi/modem ya da ani sunucu kesintisi)
    """
    if not (hasattr(e, "rcvd") and hasattr(e, "sent")):
        return None
    rcvd, sent = e.rcvd, e.sent
    if rcvd is not None:
        what = _CLOSE_CODES.get(rcvd.code, "özel kod" if rcvd.code >= 4000 else "")
        reason = f" '{rcvd.reason}'" if rcvd.reason else ""
        return f"SUNUCU kapattı: kod {rcvd.code}{' ' + what if what else ''}{reason}"
    if sent is not None:
        if "ping" in (sent.reason or "").lower():
            return ("PING ZAMAN AŞIMI: sunucudan 20 sn yanıt gelmedi "
                    "(ağ gecikmesi/dalgalanma ya da sunucu yoğun)")
        return f"bot kapattı: kod {sent.code} '{sent.reason}'"
    return ("kapanış mesajı olmadan ANİDEN kesildi "
            "(genelde internet/Wi-Fi/modem dalgalanması ya da sunucuda ani kesinti)")


class FomoAlertSource:
    def __init__(self, ws_url: str, api_key: str, traders: list[str], chains: list[str], on_status=None):
        self.ws_url, self.api_key, self.traders, self.chains = ws_url, api_key, traders, chains
        self.on_status = on_status or (lambda msg: None)

    async def stream(self):
        import websockets  # geç import: testlerde gerekmesin

        backoff = 1
        while True:
            try:
                # API anahtarı URL'de; URL'yi asla loglamıyoruz.
                async with websockets.connect(
                    f"{self.ws_url}?key={self.api_key}", ping_interval=20, ping_timeout=20
                ) as ws:
                    # ÖNEMLİ: "subscribe" mesajı önceki filtreyi DEĞİŞTİRİR (birden çok trader/zincir
                    # için ayrı ayrı göndermek yalnızca sonuncusunu bırakır). Bu yüzden abone olmuyoruz:
                    # genel akışı alıp trader/zincir filtresini kendimiz uyguluyoruz (Engine.on_alert).
                    log.info("WebSocket bağlandı (genel akış; filtre bot tarafında)")
                    backoff = 1
                    self.on_status("Bağlandı - alert bekleniyor")
                    async for raw in ws:
                        try:
                            data = json.loads(raw)
                        except json.JSONDecodeError:
                            continue
                        if isinstance(data, dict) and data.get("type") == "welcome":
                            delay = data.get("delaySeconds")
                            self.on_status("Bağlandı - alert bekleniyor" + (
                                f" (gecikme: {delay} sn)" if delay else " (gerçek zamanlı)"))
                        yield data
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                msg = str(e)
                code = getattr(getattr(e, "response", None), "status_code", None) or getattr(e, "status_code", None)
                hint = ""
                if code in (401, 403):
                    hint = " (API anahtarı geçersiz olabilir)"
                elif code in (409, 429):
                    hint = " (aynı anahtarla başka bir bağlantı/program açık olabilir ya da istek sınırı)"
                body = ""
                try:  # sunucunun yanıt gövdesi (ör. kota/limit mesajı) sebebi açıklayabilir; anahtar içermez
                    raw = getattr(getattr(e, "response", None), "body", b"") or b""
                    body = raw.decode("utf-8", "replace")[:300].replace(f"key={self.api_key}", "key=***")
                except Exception:  # noqa: BLE001
                    pass
                closed = describe_close(e)
                if code:
                    hint = f" HTTP {code}{hint}" + (f" gövde={body!r}" if body else "")
                elif closed:
                    hint = f": {closed}"
                elif type(e).__name__ == "gaierror":
                    hint = ": adres çözümlenemedi - bu bilgisayarın interneti/DNS'i o an çalışmıyor"
                elif "401" in msg or "403" in msg:
                    hint = " (API anahtarı geçersiz olabilir)"
                if self.api_key:
                    hint = hint.replace(self.api_key, "***")
                log.warning("WebSocket koptu (%s%s), %ss sonra yeniden denenecek", type(e).__name__, hint, backoff)
                self.on_status(f"Bağlantı yok{hint}, {backoff} sn sonra tekrar denenecek")
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)
