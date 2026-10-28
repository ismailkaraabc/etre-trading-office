"""Telegram bildirimleri (opsiyonel). Sadece bilgilendirme amaçlıdır; hiçbir
gerçek işlem yapmaz ve gönderim başarısız olsa bile simülasyonu etkilemez.

Kurulum: @BotFather'dan bir bot ve token alın, botunuza (veya eklediğiniz bir
gruba) Telegram'dan bir mesaj gönderin, sonra Ayarlar sayfasındaki
"Chat id bul" düğmesiyle (bkz. find_chat_id) chat id'yi otomatik bulun.
"""
from __future__ import annotations

import logging
import re

import httpx

log = logging.getLogger("telegram")

# BotFather'ın mesajını olduğu gibi kopyalayıp yapıştıranlar için: kullanıcı genelde
# sadece token'ı değil, "Use this token..." gibi çevresindeki metni/satır sonlarını da
# yapıştırıyor. Ham metnin içinden gerçek token/chat-id kalıbını ayıklamaya çalışırız;
# bulamazsak en azından TÜM boşluk karakterlerini (yeni satır dahil) temizleriz ki
# httpx'in "Invalid non-printable ASCII character in URL" hatasıyla çökmesin.
_TOKEN_RE = re.compile(r"\d{6,}:[A-Za-z0-9_-]{20,}")
_CHAT_ID_RE = re.compile(r"-?\d+")


def clean_token(raw: str) -> str:
    raw = (raw or "").strip()
    m = _TOKEN_RE.search(raw)
    return m.group(0) if m else re.sub(r"\s+", "", raw)


def clean_chat_id(raw: str) -> str:
    raw = (raw or "").strip()
    m = _CHAT_ID_RE.search(raw)
    return m.group(0) if m else re.sub(r"\s+", "", raw)


class TelegramNotifier:
    def __init__(self, token: str = "", chat_id: str = "", enabled: bool = False, timeout: float = 10.0):
        self.token = clean_token(token)
        self.chat_id = clean_chat_id(chat_id)
        self.enabled = bool(enabled and self.token and self.chat_id)
        self.timeout = timeout

    async def send(self, text: str) -> bool:
        """Bildirim gönderir; hata olursa sadece loglar (botu düşürmez). Gönderildiyse True."""
        if not self.enabled:
            return False
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload = {"chat_id": self.chat_id, "text": text, "parse_mode": "HTML",
                   "disable_web_page_preview": True}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                r = await client.post(url, json=payload)
                new_id = _migrated_id(r)
                if new_id:  # grup süper gruba yükseltildi: Telegram yeni id'yi bildiriyor -> ona geç, tekrar gönder
                    log.warning("Telegram grubu süper gruba yükseltilmiş; chat id %s -> %s olarak güncellendi "
                                "(Ayarlar'daki chat id'yi de bununla değiştirin)", self.chat_id, new_id)
                    self.chat_id = payload["chat_id"] = new_id
                    r = await client.post(url, json=payload)
                if r.status_code != 200:
                    log.warning("telegram gönderilemedi (HTTP %s): %s", r.status_code, r.text[:200])
                    return False
                return True
        except Exception as e:  # noqa: BLE001 - ağ sorunu simülasyonu etkilemesin
            log.warning("telegram gönderilemedi: %s", e)
            return False

    async def test(self) -> tuple[bool, str]:
        """Ayarlar ekranındaki 'Test et' düğmesi için: gerçekten gönderip sonucu döner."""
        token, chat_id = self.token, self.chat_id
        if not token or not chat_id:
            return False, "Bot token veya chat id boş."
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                r = await client.post(url, json={"chat_id": chat_id, "text": "✅ FOMO Sim botu bağlandı."})
                name = await bot_username(client, token) if r.status_code in (400, 403) else None
        except Exception as e:  # noqa: BLE001
            return False, f"Bağlantı hatası: {e}"
        if r.status_code == 200:
            return True, "Test mesajı gönderildi, Telegram'ı kontrol edin."
        if r.status_code == 401:
            return False, "Token geçersiz (401)."
        if r.status_code in (400, 403):
            who = f"@{name}" if name else "bu token'ın botu"
            text = r.text.lower()
            if "chat not found" in text or "not a member" in text or "kicked" in text or r.status_code == 403:
                return False, (f"Telegram bu sohbete ulaşamıyor.\n\nProgramdaki token {who} botuna ait. "
                               f"Gruba eklediğin bot gerçekten {who} mi? Grubun üye listesinde tam bu ismi ara; "
                               "yoksa gruba bunu ekle (kanal ise yönetici olarak). Sonra 'Chat id bul'a bas.\n\n"
                               f"Telegram'ın cevabı: {r.text[:150]}")
            return False, f"Chat id hatalı olabilir ({r.status_code}): {r.text[:200]}"
        return False, f"Telegram hata ({r.status_code}): {r.text[:200]}"


def _migrated_id(r) -> str | None:
    """'group chat was upgraded to a supergroup' yanıtındaki yeni chat id (yoksa None)."""
    if r.status_code != 400:
        return None
    try:
        new_id = ((r.json() or {}).get("parameters") or {}).get("migrate_to_chat_id")
    except Exception:  # noqa: BLE001
        return None
    return str(new_id) if new_id else None


def build_notifier(cfg) -> TelegramNotifier:
    n = cfg.notify
    return TelegramNotifier(token=n.telegram_token, chat_id=n.telegram_chat_id, enabled=n.telegram_enabled)


async def find_chat_id(token: str, timeout: float = 10.0) -> dict:
    """Chat id'yi elle aramak yerine otomatik bulur.

    Kullanıcı önce Telegram'da botuna (veya botun eklendiği bir gruba) herhangi
    bir mesaj göndermiş olmalı; biz de Telegram'ın getUpdates uç noktasından o
    mesajın geldiği sohbetin id'sini okuruz.

    Döner: {"ok": bool, "chat_id": str|None, "label": str, "message": str}
    """
    token = clean_token(token)
    if not token:
        return {"ok": False, "chat_id": None, "label": "", "message": "Önce bot token girin."}
    # offset=-100: kuyruğun SONUNDAKİ (en yeni) 100 güncellemeyi ister. Varsayılan istek en ESKİ 100'ü
    # döndürdüğü için, birikmiş güncelleme çoksa botun gruba yeni eklenmesi hiç görünmeyebiliyordu.
    url = f"https://api.telegram.org/bot{token}/getUpdates?offset=-100&limit=100"
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.get(url)
            name = await bot_username(client, token) if r.status_code == 200 else None
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "chat_id": None, "label": "", "message": f"Bağlantı hatası: {e}"}
    if r.status_code == 401:
        return {"ok": False, "chat_id": None, "label": "", "message": "Token geçersiz (401). Bot token'ı kontrol edin."}
    if r.status_code != 200:
        return {"ok": False, "chat_id": None, "label": "",
                "message": f"Telegram hata ({r.status_code}): {r.text[:200]}"}
    try:
        results = (r.json() or {}).get("result") or []
    except Exception:  # noqa: BLE001
        return {"ok": False, "chat_id": None, "label": "", "message": "Telegram'dan beklenmeyen yanıt geldi."}
    chats = collect_chats(results)
    who = f"@{name}" if name else "botunuzu"
    if not chats:
        return {"ok": False, "chat_id": None, "label": "", "chats": [], "bot": name, "message":
                f"Henüz mesaj bulunamadı. Programdaki token {who} botuna ait. Telegram'da bu botu açıp (ya da "
                "bir gruba ekleyip) herhangi bir mesaj gönderin, sonra tekrar 'Chat id bul'a basın."}
    # Grup/kanal varsa onu tercih et: kullanıcı bota özelden de yazmış olsa bile amaç genelde gruba göndermek.
    groups = [c for c in chats if c["type"] != "private"]
    best = groups[0] if groups else chats[0]
    out = {"ok": True, "chat_id": best["id"], "label": best["label"], "is_group": best["type"] != "private",
           "chats": chats, "bot": name, "message": "Bulundu."}
    if not groups:
        out["message"] = group_hint(name)
    return out


def group_hint(name: str | None) -> str:
    who = f"@{name}" if name else "programdaki token'ın botu"
    return (f"Grup bulunamadı. Programdaki token {who} botuna ait - gruba eklenen bot tam olarak bu mu? "
            f"Grubun üye listesinde {who} yoksa gruba bunu ekleyin (kanal ise yönetici olarak), grupta "
            f"{who} diye etiketleyerek bir mesaj yazın ve 'Chat id bul'a tekrar basın.")


async def bot_username(client, token: str) -> str | None:
    """Token'ın hangi bota ait olduğunu söyler (getMe). Hata olursa None."""
    try:
        r = await client.get(f"https://api.telegram.org/bot{token}/getMe")
        res = (r.json() or {}).get("result") if r.status_code == 200 else None
        return res.get("username") if isinstance(res, dict) else None
    except Exception:  # noqa: BLE001
        return None


def _label(chat: dict) -> str:
    return chat.get("title") or (f"@{chat['username']}" if chat.get("username") else chat.get("first_name") or "")


def collect_chats(results: list) -> list[dict]:
    """getUpdates sonucundaki TÜM sohbetleri (en yeni önce) çıkarır.

    - Botun gruba eklenmesi (my_chat_member) gruptaki gizlilik ayarından bağımsız her zaman gelir,
      bu yüzden grupta mesaj bota ulaşmasa bile grup bulunur.
    - Grup "süper gruba" çevrilince Telegram id'yi değiştirir (migrate_to_chat_id); eski id
      artık çalışmaz, yeni id kullanılır.
    - Bot gruptan çıkarıldıysa (left/kicked) o grup listeden düşer.
    """
    seen: dict[str, dict] = {}
    migrated: dict[str, str] = {}
    order = 0
    for upd in results:
        if not isinstance(upd, dict):
            continue
        for key in ("message", "edited_message", "channel_post", "edited_channel_post",
                    "my_chat_member", "chat_member"):
            obj = upd.get(key)
            if not isinstance(obj, dict) or not isinstance(obj.get("chat"), dict):
                continue
            chat = obj["chat"]
            cid = str(chat.get("id"))
            order += 1
            if obj.get("migrate_to_chat_id"):
                new_id = str(obj["migrate_to_chat_id"])
                migrated[cid] = new_id
                seen[new_id] = {"id": new_id, "type": "supergroup", "label": _label(chat), "order": order,
                                "active": True}
                continue
            active = seen.get(cid, {}).get("active", True)
            if key == "my_chat_member":
                status = ((obj.get("new_chat_member") or {}).get("status") or "")
                active = status not in ("left", "kicked")
            seen[cid] = {"id": cid, "type": chat.get("type") or "private", "label": _label(chat),
                         "order": order, "active": active}
    chats = [c for c in seen.values() if c["active"] and c["id"] not in migrated]
    chats.sort(key=lambda c: c["order"], reverse=True)
    return [{"id": c["id"], "type": c["type"], "label": c["label"]} for c in chats]
