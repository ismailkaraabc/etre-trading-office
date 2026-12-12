"""Ofis planı v3: statik katmanlar, kapılar, yürünebilirlik (her oda koridora bağlı), sahne, oda kesitleri, piksel3 atlas."""
import io
import time
from collections import deque

from _ortak import check, bitir
from etre import ofis3, piksel3

st = ofis3.statik()
check("boyutlar 64x34 karo", st["tw"] == 64 and st["th"] == 34 and st["w"] == 2048 and st["h"] == 1088)
check("11 oda (koridor dahil)", len(st["rooms"]) == 11)
check("her odanın kapısı + giriş", set(st["doors"]) == set(ofis3.ROOMS) | {"giris"})
walk = [[c == "1" for c in row] for row in st["walk"]]


def erisilebilir(a, b):
    q = deque([a])
    seen = {a}
    while q:
        x, y = q.popleft()
        if (x, y) == b:
            return True
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < 64 and 0 <= ny < 34 and walk[ny][nx] and (nx, ny) not in seen:
                seen.add((nx, ny))
                q.append((nx, ny))
    return False


giris = tuple(st["giris"])
check("girişten her odanın iç karosuna yol var", all(erisilebilir(giris, tuple(d[1])) for rid, d in st["doors"].items() if rid != "giris"))
check("her ev karosu yürünebilir ve erişilebilir", all(walk[y][x] and erisilebilir(giris, (x, y)) for x, y in ofis3.EV.values()))
check("trader slotları erişilebilir", all(erisilebilir(giris, s) for s in ofis3.SPOT_SLOTS + ofis3.LEV_SLOTS))
check("çaycı ve temizlikçi rotası yürünebilir", all(walk[y][x] for x, y in ofis3.CAYCI_ROTA + ofis3.TEMIZLIKCI_ROTA))
check("toplantı noktaları yürünebilir", all(walk[y][x] for x, y in ofis3.MEETING_SPOTS.values()))
check("30 spot + 16 kaldıraç slotu", len(ofis3.SPOT_SLOTS) == 30 and len(ofis3.LEV_SLOTS) == 16)

spot = [dict(id=i, handle=f"trader{i}", pnl_pct=i - 3, state="in") for i in range(40)]
lev = [dict(id=f"0x{i}", handle=f"lev{i}", pnl_pct=5, state="in") for i in range(20)]
sc = ofis3.build_scene({"patron": {"state": "smoke", "bubble": "deneme"}, "lab1_3": {"dot": "g", "label": "S04"}}, spot, lev,
                       {"meeting": False, "patron": True, "cash_level": 3, "mess": 2, "signs": {"makam": "X" * 80}})
ids = {a["id"] for a in sc["actors"]}
check("tüm kadro + 30 + 16 trader sahnede (fazlası kesilir)", len([i for i in ids if i.startswith("tr_")]) == 30 and len([i for i in ids if i.startswith("lv_")]) == 16
      and all(k in ids for k in ofis3.EV))
check("patron balonu ve state", next(a for a in sc["actors"] if a["id"] == "patron")["state"] == "smoke" and next(a for a in sc["actors"] if a["id"] == "patron")["bubble"] == "deneme")
check("analist etiketi ve noktası", next(a for a in sc["actors"] if a["id"] == "lab1_3")["label"] == "S04")
check("dinamik eşya: nakit + evrak", any(d[0].startswith("cash_") for d in sc["dyn"]) and sum(1 for d in sc["dyn"] if d[0].startswith("papers_")) == 6)
check("uzun tabela kırpıldı", all(len(lb["text"]) < 60 for lb in sc["labels"]))
sc2 = ofis3.build_scene({}, [], [], {"meeting": True, "patron": False})
pt = next(a for a in sc2["actors"] if a["id"] == "patron")
check("patron mesai dışı -> away", pt["state"] == "away")
fm = next(a for a in sc2["actors"] if a["id"] == "finans")
check("toplantıda yönetici makam masasında", tuple(fm["tile"]) == ofis3.MEETING_SPOTS["finans"])
t = time.time()
png = ofis3.render(sc, 1)
check("tüm ofis png", png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 50000)
room = ofis3.room_png(sc, "makam", 2, {"patron": "Çok şükür zenginim, uzun bir cümle ile balon sarması test"})
from PIL import Image
im = Image.open(io.BytesIO(room))
check("makam kesiti 2x ve makul boyut", im.width > 1000 and im.height > 700)
check("render hızı < 6 sn", time.time() - t < 6)
S = piksel3.sprites()
check("atlas: 79 karakter idle + eşya", sum(1 for k in S if k.startswith("ch_") and k.endswith("_idle")) == 79 and "desk_exec" in S and "meeting_table" in S)
check("patron puro / sayım kareleri", "ch_patron_smoke" in S and "ch_patron_count" in S and "ch_cayci_tray" in S and "ch_temizlikci_mop" in S)
check("mesai saati mantığı", ofis3.patron_mesaide(time.mktime(time.strptime("2026-10-15 10:00", "%Y-%m-%d %H:%M"))) and
      not ofis3.patron_mesaide(time.mktime(time.strptime("2026-10-15 19:00", "%Y-%m-%d %H:%M"))))
bitir()
