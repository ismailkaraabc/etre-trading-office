"""Ofis planı v3.1: gerçek kat planı (64x34 karo, 32 px), 10 oda + koridor, kapılar, yürünebilir ızgara, kadro yerleşimi, rotalar.

Üst sıra (8 iç satır): Makam (lüks), Sekreterlik (karar arşivi), Finans Departmanı, Denetim, Haberleşme.
Koridor (3 satır): resepsiyon, bekleme bankları, çay ocağı, su sebili, ana giriş (sol uç).
Alt sıra (16 iç satır): Trader odası (spot, 30 masa), Kaldıraç odası (16 masa), Lab 1 (müdür + 20 analist), Lab 2 (müdür + 20), Arşiv.
Sahne sözlüğü: statik katmanlar (tiles / back / front / rooms / doors / walk) + dinamik aktörler (ev konumu, durum, etiket,
balon, gezinme noktaları), dinamik eşya (nakit yığını, evrak dağınıklığı), patron mesaisi, toplantı. JS animasyonu üretir;
Python (Tuval) Telegram için oda kesitlerini çizer. Karakterler masada oturur (sit / sit_work), gezerken ayağa kalkar.
Karo koordinatları: (tx, ty); piksel = karo * 32. Uzun eşya "taban karosu" ile konur (yüksekliği yukarı taşar).
"""
from __future__ import annotations

import time
from functools import lru_cache

from . import piksel3 as px

T = px.TILE
W_T, H_T = 64, 34
W_PX, H_PX = W_T * T, H_T * T

ROOMS = {
    "makam":     dict(ad="Makam · Patron",        x0=0,  y0=0,  x1=17, y1=10, floor="lux",      wall="face_lux", kapi=(8, 10), cift=True),
    "sekreter":  dict(ad="Sekreterlik",           x0=17, y0=0,  x1=24, y1=10, floor="parquet",  wall="face",     kapi=(20, 10)),
    "finans":    dict(ad="Finans Departmanı",     x0=24, y0=0,  x1=38, y1=10, floor="marble",   wall="face",     kapi=(31, 10)),
    "denetim":   dict(ad="Denetim",               x0=38, y0=0,  x1=49, y1=10, floor="tile",     wall="face",     kapi=(43, 10)),
    "haber":     dict(ad="Haberleşme",            x0=49, y0=0,  x1=63, y1=10, floor="carpet_b", wall="face",     kapi=(56, 10)),
    "spot":      dict(ad="Trader Odası · Spot",   x0=0,  y0=15, x1=21, y1=33, floor="wood",     wall="face",     kapi=(10, 15)),
    "lev":       dict(ad="Kaldıraç Odası",        x0=21, y0=15, x1=35, y1=33, floor="marble",   wall="face_lux", kapi=(28, 15)),
    "lab1":      dict(ad="Lab 1 · Solana",        x0=35, y0=15, x1=46, y1=33, floor="lab",      wall="face_lab", kapi=(40, 15)),
    "lab2":      dict(ad="LAB 2 · HYPERLIQUID",   x0=46, y0=15, x1=57, y1=33, floor="lab",      wall="face_lab", kapi=(52, 15)),
    "arsiv":     dict(ad="Arşiv",                 x0=57, y0=15, x1=63, y1=33, floor="dark",     wall="face_dark", kapi=(60, 15)),
}
KORIDOR = dict(y0=12, y1=14)
GIRIS = (0, 13)


def _grid_desks(xs, ys, kind="pc"):
    return [(f"desk_{kind}_on", x, y, True) for y in ys for x in xs]


SPOT_XS, SPOT_YS = (2, 5, 8, 11, 14, 17), (18, 21, 24, 27, 30)
LEV_XS, LEV_YS = (23, 26, 29, 32), (18, 21, 24, 27)
LAB1_XS, LAB_YS = (37, 39, 41, 43, 45), (20, 23, 26, 29)
LAB2_XS = (48, 50, 52, 54, 56)
HABER_XS, HABER_YS = (51, 53, 55, 57, 59), (3, 7)

FURNITURE: dict[str, list] = {
    "makam": [("rug_lux", 10, 7, False), ("desk_exec", 5, 4, True), ("chair_leather", 5, 5, False), ("cigar_ash", 7, 4, False),
              ("meeting_table", 10, 4, True), ("chair_office", 10, 2, False), ("chair_office", 11, 2, False), ("chair_office", 12, 2, False),
              ("chair_office", 10, 5, False), ("chair_office", 11, 5, False), ("chair_office", 12, 5, False), ("chair_office", 9, 3, False), ("chair_office", 13, 3, False),
              ("sofa", 2, 8, True), ("coffee_table", 4, 8, True), ("bar_cart", 15, 3, True), ("trophy_case", 16, 7, True),
              ("plant_big", 16, 9, True), ("lamp_floor", 1, 9, True), ("bookshelf", 2, 2, True), ("bookshelf", 3, 2, True),
              ("chandelier", 8, 1, False), ("painting_portrait", 6, 1, False), ("painting_gold", 12, 1, False), ("wall_window", 14, 1, False),
              ("safe_big", 1, 6, True)],
    "sekreter": [("desk_secretary", 20, 4, True), ("chair_office", 20, 5, False), ("filing_low", 23, 3, True), ("filing_tall", 18, 2, True),
                 ("archive_boxes", 18, 8, True), ("plant_small", 23, 9, True), ("painting_abstract", 21, 1, False), ("clock", 19, 1, False)],
    "finans": [("desk_plain", 30, 4, True), ("chair_office", 30, 5, False), ("banknotes", 31, 4, True), ("coin_tray", 29, 4, True),
               ("desk_pc_on", 27, 7, True), ("chair_office", 27, 8, False), ("desk_pc_on", 34, 7, True), ("chair_office", 34, 8, False),
               ("safe_big", 36, 4, True), ("filing_tall", 25, 2, True), ("filing_tall", 26, 2, True), ("whiteboard", 28, 1, False),
               ("wall_window", 33, 1, False), ("plant_big", 37, 9, True), ("printer", 25, 9, True), ("wall_window", 35, 1, False)],
    "denetim": [("desk_pc_on", 42, 5, True), ("chair_office", 42, 6, False), ("server_0", 47, 3, True), ("server_1", 47, 5, True),
                ("server_2", 47, 7, True), ("tv_wall", 39, 1, False), ("whiteboard", 44, 1, False), ("filing_tall", 40, 2, True),
                ("papers_1", 41, 8, False), ("printer", 45, 9, True), ("plant_small", 39, 9, True), ("wall_window", 46, 1, False)],
    "haber": _grid_desks(HABER_XS, HABER_YS) + [("chair_office", x, y + 1, False) for y in HABER_YS for x in HABER_XS]
             + [("desk_pc_chart", 61, 5, True), ("chair_office", 61, 6, False), ("tv_wall", 51, 1, False), ("ticker", 54, 1, False),
                ("world_map", 58, 1, False), ("copier", 62, 9, True), ("printer", 50, 9, True), ("coffee_machine", 50, 2, True),
                ("plant_big", 62, 3, True)],
    "spot": _grid_desks(SPOT_XS, SPOT_YS) + [("chair_office", x, y + 1, False) for y in SPOT_YS for x in SPOT_XS]
            + [("wall_window", 3, 16, False), ("painting_abstract", 6, 16, False), ("wall_window", 14, 16, False), ("ticker", 17, 16, False),
               ("water_cooler", 19, 18, True), ("plant_small", 19, 32, True), ("plant_small", 1, 32, True)],
    "lev": _grid_desks(LEV_XS, LEV_YS) + [("chair_office", x, y + 1, False) for y in LEV_YS for x in LEV_XS]
           + [("tv_wall", 22, 16, False), ("ticker", 31, 16, False), ("plant_big", 34, 32, True), ("plant_big", 22, 32, True),
              ("water_cooler", 34, 18, True), ("painting_gold", 25, 16, False), ("sofa", 24, 31, True), ("coffee_table", 26, 31, True)],
    "lab1": _grid_desks(LAB1_XS, LAB_YS, "lab") + [("chair_office", x, y + 1, False) for y in LAB_YS for x in LAB1_XS]
            + [("desk_lab_chart", 37, 17, True), ("chair_office", 37, 18, False), ("whiteboard", 36, 16, False), ("wall_window", 43, 16, False),
               ("filing_low", 45, 17, True), ("server_0", 36, 31, True), ("plant_small", 36, 32, True)],
    "lab2": _grid_desks(LAB2_XS, LAB_YS, "lab") + [("chair_office", x, y + 1, False) for y in LAB_YS for x in LAB2_XS]
            + [("desk_lab_chart", 55, 17, True), ("chair_office", 55, 18, False), ("whiteboard", 47, 16, False), ("wall_window", 50, 16, False),
               ("filing_low", 48, 17, True), ("server_1", 47, 31, True), ("plant_small", 47, 32, True)],
    "arsiv": [("filing_tall", 58, 18, True), ("filing_tall", 58, 20, True), ("filing_tall", 58, 22, True), ("filing_tall", 58, 24, True),
              ("filing_tall", 58, 26, True), ("bookshelf", 62, 18, True), ("bookshelf", 62, 20, True), ("bookshelf", 62, 22, True),
              ("server_0", 62, 25, True), ("server_2", 62, 27, True), ("desk_plain", 60, 30, True), ("chair_office", 60, 31, False),
              ("archive_boxes", 58, 32, True), ("archive_boxes", 62, 32, True), ("wall_window", 61, 16, False)],
    "koridor": [("desk_reception", 29, 13, True), ("bench", 4, 14, True), ("bench", 44, 14, True), ("samovar", 1, 12, True),
                ("water_cooler", 62, 13, True), ("plant_big", 16, 12, True), ("plant_big", 40, 12, True), ("mop_bucket", 62, 14, True),
                ("painting_abstract", 14, 11, False), ("clock", 34, 11, False), ("painting_gold", 24, 11, False), ("painting_portrait", 47, 11, False),
                ("plant_small", 36, 14, True)],
}

EV = {
    "patron": (5, 5), "sekreter": (20, 5), "finans": (30, 5), "finans_1": (27, 8), "finans_2": (34, 8), "denetci": (42, 6),
    "haber_sef": (61, 6), "gozcu": (18, 20), "lab1_mudur": (37, 18), "lab2_mudur": (55, 18), "arsivci": (60, 31),
    "cayci": (2, 13), "temizlikci": (61, 14),
}
for _i, _x in enumerate(HABER_XS):
    EV[f"haberci_{_i}"] = (_x, HABER_YS[0] + 1)
    EV[f"haberci_{_i + 5}"] = (_x, HABER_YS[1] + 1)
_LAB_SLOTS = [(x, y + 1) for y in LAB_YS for x in LAB1_XS]
for _i in range(20):
    EV[f"lab1_{_i}"] = _LAB_SLOTS[_i]
    EV[f"lab2_{_i}"] = (_LAB_SLOTS[_i][0] + 11, _LAB_SLOTS[_i][1])
SPOT_SLOTS = [(x, y + 1) for y in SPOT_YS for x in SPOT_XS]      # 30
LEV_SLOTS = [(x, y + 1) for y in LEV_YS for x in LEV_XS]         # 16
MEETING_SPOTS = {"patron": (11, 2), "finans": (10, 2), "haber_sef": (12, 2), "denetci": (9, 3), "lab1_mudur": (10, 5),
                 "lab2_mudur": (11, 5), "arsivci": (12, 5), "gozcu": (13, 3), "sekreter": (13, 4)}
SPOTS = {
    "patron": [(3, 7), (13, 8), (15, 5), (2, 6)], "sekreter": [(22, 7), (19, 6)], "finans": [(28, 2), (36, 8), (31, 6)],
    "finans_1": [(26, 3), (30, 6)], "finans_2": [(35, 3), (31, 6)], "denetci": [(45, 3), (40, 8), (46, 8)],
    "haber_sef": [(53, 2), (60, 8)], "gozcu": [(3, 20), (9, 23), (15, 29), (24, 20), (30, 26), (33, 23), (19, 21)],
    "lab1_mudur": [(41, 18), (44, 31), (36, 27)], "lab2_mudur": [(50, 18), (49, 31), (56, 27)], "arsivci": [(60, 19), (60, 25), (60, 32)],
}
CAYCI_ROTA = [(2, 13), (20, 8), (31, 8), (42, 7), (55, 9), (2, 13), (10, 20), (28, 20), (40, 19), (52, 19), (60, 29), (2, 13)]
TEMIZLIKCI_ROTA = [(61, 14), (56, 8), (44, 8), (33, 8), (21, 8), (12, 8), (20, 13), (8, 20), (25, 26), (42, 30), (51, 29), (60, 31), (61, 14)]
UNVAN = {"patron": "ETRE", "sekreter": "SEKRETER", "finans": "MUHASEBE MD", "finans_1": "MUHASEBE", "finans_2": "MUHASEBE", "denetci": "DENETÇİ",
         "haber_sef": "HABER ŞEFİ", "gozcu": "GÖZCÜ TEYZE", "lab1_mudur": "LAB1 MÜDÜRÜ", "lab2_mudur": "LAB2 MÜDÜRÜ", "arsivci": "ARŞİVCİ",
         "cayci": "ÇAYCI", "temizlikci": "TEMİZLİK"}
ODA_ICI = {"patron": "makam", "sekreter": "sekreter", "finans": "finans", "finans_1": "finans", "finans_2": "finans", "denetci": "denetim",
           "haber_sef": "haber", "gozcu": "spot", "lab1_mudur": "lab1", "lab2_mudur": "lab2", "arsivci": "arsiv", "cayci": "koridor",
           "temizlikci": "koridor"}
for _i in range(10):
    ODA_ICI[f"haberci_{_i}"] = "haber"
    UNVAN[f"haberci_{_i}"] = f"H{_i + 1}"
for _i in range(20):
    ODA_ICI[f"lab1_{_i}"], ODA_ICI[f"lab2_{_i}"] = "lab1", "lab2"
    UNVAN[f"lab1_{_i}"] = UNVAN[f"lab2_{_i}"] = f"S{_i + 1:02d}"
KUCUK_ETIKET = ("lab1_", "lab2_", "haberci_")


def sprite_h(name: str) -> int:
    im = px.sprites().get(name)
    return (im.height // T) if im is not None else 1


def sprite_w(name: str) -> int:
    im = px.sprites().get(name)
    return (im.width // T) if im is not None else 1


@lru_cache(maxsize=1)
def statik() -> dict:
    tiles: list = []
    walk = [[False] * W_T for _ in range(H_T)]
    for rid, r in ROOMS.items():
        for y in range(r["y0"] + 2, r["y1"]):
            for x in range(r["x0"] + 1, r["x1"]):
                tiles.append((f"floor_{r['floor']}", x * T, y * T))
                walk[y][x] = True
    for y in range(KORIDOR["y0"], KORIDOR["y1"] + 1):
        for x in range(1, W_T - 1):
            tiles.append((("floor_runner" if y == 13 else "floor_stone"), x * T, y * T))
            walk[y][x] = True
    for rid, r in ROOMS.items():
        for x in range(r["x0"], r["x1"] + 1):
            tiles.append(("wall_top", x * T, r["y0"] * T))
            tiles.append((f"wall_{r['wall']}", x * T, (r["y0"] + 1) * T))
            tiles.append(("wall_top", x * T, r["y1"] * T))
        for y in range(r["y0"], r["y1"] + 1):
            tiles.append(("wall_side", r["x0"] * T, y * T))
            tiles.append(("wall_side", r["x1"] * T, y * T))
    yf = KORIDOR["y0"] - 1
    for x in range(0, W_T):
        tiles.append(("wall_face", x * T, yf * T))
    for x in (0, W_T - 1):
        for y in range(yf, KORIDOR["y1"] + 2):
            tiles.append(("wall_side", x * T, y * T))
    doors = {}
    for rid, r in ROOMS.items():
        kx, ky = r["kapi"]
        if r["y0"] == 0:
            tiles.append(("wall_door_double" if r.get("cift") else "wall_door_open", kx * T, yf * T))
            for dx in range(2 if r.get("cift") else 1):
                walk[r["y1"]][kx + dx] = walk[yf][kx + dx] = True
                tiles.append(("floor_stone", (kx + dx) * T, r["y1"] * T))
            doors[rid] = [(kx + (1 if r.get("cift") else 0), KORIDOR["y0"]), (kx, r["y1"] - 1)]
        else:
            tiles.append(("wall_door_open", kx * T, (r["y0"] + 1) * T))
            walk[r["y0"]][kx] = walk[r["y0"] + 1][kx] = True
            tiles.append(("floor_stone", kx * T, r["y0"] * T))
            doors[rid] = [(kx, KORIDOR["y1"]), (kx, r["y0"] + 2)]
    gx, gy = GIRIS
    tiles.append(("wall_door_open", gx * T, gy * T))
    walk[gy][gx] = True
    doors["giris"] = [(gx, gy), (gx + 1, gy)]
    back, front = [], []
    for rid, items in FURNITURE.items():
        for sp, tx, ty, engel in items:
            h, w = sprite_h(sp), sprite_w(sp)
            y_px = ty * T - (h - 1) * T
            on_wall = (ty in (1, yf, 16)) and not engel
            (back if (on_wall or sp.startswith(("rug", "papers", "cigar")) or sp.startswith("chair")) else front).append((sp, tx * T, y_px))
            if engel:
                for dx in range(w):
                    for dy in range(h if sp.startswith(("filing_tall", "bookshelf", "server")) else 1):
                        yy = ty - dy
                        if 0 <= yy < H_T and 0 <= tx + dx < W_T:
                            walk[yy][tx + dx] = False
    rooms = [dict(id=rid, ad=r["ad"], x0=(r["x0"] + 1) * T, y0=(r["y0"] + 2) * T, x1=r["x1"] * T, y1=r["y1"] * T,
                  sign=(r["x0"] + 1, r["y0"])) for rid, r in ROOMS.items()]
    rooms.append(dict(id="koridor", ad="Koridor", x0=T, y0=KORIDOR["y0"] * T, x1=(W_T - 1) * T, y1=(KORIDOR["y1"] + 1) * T, sign=(29, KORIDOR["y0"] - 2)))
    return dict(w=W_PX, h=H_PX, tw=W_T, th=H_T, ts=T, tiles=tiles, back=back, front=front, rooms=rooms, doors=doors,
                walk=["".join("1" if c else "0" for c in row) for row in walk], giris=list(GIRIS), kucuk=list(KUCUK_ETIKET))


def feet(tx: int, ty: int) -> tuple:
    return tx * T, ty * T - 16


def oda_of(tx: int, ty: int) -> str | None:
    for rid, r in ROOMS.items():
        if r["x0"] < tx < r["x1"] and r["y0"] + 1 < ty < r["y1"]:
            return rid
    if KORIDOR["y0"] <= ty <= KORIDOR["y1"]:
        return "koridor"
    return None


def patron_mesaide(now: float | None = None, bas: int = 8, bit: int = 17) -> bool:
    lt = time.localtime(now or time.time())
    return bas <= lt.tm_hour < bit


def build_scene(ajanlar: dict, spot: list[dict], lev: list[dict], durum: dict, now: float | None = None) -> dict:
    now = now or time.time()
    st = statik()
    actors = []
    meeting = bool(durum.get("meeting"))
    for aid, home in EV.items():
        a = ajanlar.get(aid) or {}
        state = a.get("state") or ("work" if aid not in ("cayci", "temizlikci") else "walk")
        if aid == "patron" and not durum.get("patron", True):
            state = "away"
        hx, hy = home
        if meeting and aid in MEETING_SPOTS and state != "away":
            hx, hy = MEETING_SPOTS[aid]
            state = "talk" if aid == "patron" else "idle"
        x, y = feet(hx, hy)
        actors.append(dict(id=aid, kadro=aid, x=x, y=y, tile=[hx, hy], state=state, label=a.get("label") or UNVAN.get(aid, aid.upper()),
                           sub=a.get("sub"), dot=a.get("dot"), bubble=a.get("bubble"), room=ODA_ICI.get(aid, "koridor"),
                           spots=[list(s) for s in SPOTS.get(aid, [])], rota=(CAYCI_ROTA if aid == "cayci" else TEMIZLIKCI_ROTA if aid == "temizlikci" else None),
                           home=[hx, hy], kucuk=aid.startswith(KUCUK_ETIKET)))
    for i, t in enumerate(spot[:len(SPOT_SLOTS)]):
        hx, hy = SPOT_SLOTS[i]
        x, y = feet(hx, hy)
        pnl = t.get("pnl_pct")
        actors.append(dict(id=f"tr_{t['id']}", kadro=f"spot_{i % 8}", x=x, y=y, tile=[hx, hy], state=t.get("state", "in"), label=_kisa(t.get("handle")),
                           sub=(f"{pnl:+.0f}%" if pnl is not None else None), dot=("g" if (pnl or 0) > 0 else "r" if (pnl or 0) < 0 else None),
                           bubble=t.get("bubble"), room="spot", spots=[], home=[hx, hy]))
    for i, t in enumerate(lev[:len(LEV_SLOTS)]):
        hx, hy = LEV_SLOTS[i]
        x, y = feet(hx, hy)
        pnl = t.get("pnl_pct")
        actors.append(dict(id=f"lv_{t['id']}", kadro=f"lev_{i % 8}", x=x, y=y, tile=[hx, hy], state=t.get("state", "in"), label=_kisa(t.get("handle")),
                           sub=(f"{pnl:+.0f}%" if pnl is not None else None), dot=("g" if (pnl or 0) > 0 else "r" if (pnl or 0) < 0 else None),
                           bubble=t.get("bubble"), room="lev", spots=[], home=[hx, hy]))
    dyn = []
    cl = int(durum.get("cash_level") or 0)
    if cl > 0:
        dyn.append((f"cash_{min(6, cl)}", 32 * T, 4 * T))
    if durum.get("patron_count"):
        dyn.append((f"cash_{min(6, max(2, cl))}", 7 * T, 4 * T))
    mess = int(durum.get("mess") or 0)
    if mess > 0:
        for i, (tx, ty) in enumerate(((59, 19), (61, 23), (59, 27), (61, 30), (60, 32), (59, 24), (61, 20), (60, 28))[: mess * 3]):
            dyn.append((f"papers_{min(3, 1 + (i % mess))}", tx * T, ty * T))
    labels = []
    for r in st["rooms"]:
        sx, sy = r["sign"]
        txt = durum.get("signs", {}).get(r["id"]) or r["ad"]
        maxc = max(6, (r["x1"] - r["x0"] - 12) // 12)
        if len(txt) > maxc:
            txt = txt[:maxc - 1].rstrip(" ·") + "…"
        labels.append(dict(x=sx * T + 8, y=sy * T + 8, text=txt, fg="#f6f3ea", bg="#1b1a1f", kind="room"))
    return dict(w=W_PX, h=H_PX, ts=T, actors=actors, dyn=dyn, labels=labels, meeting=meeting, patron=bool(durum.get("patron", True)),
                lights=bool(durum.get("lights", True)), ts_now=now, mood=durum.get("finans_mood"), cikanlar=durum.get("cikanlar") or {})


def _kisa(h) -> str:
    h = str(h or "?")
    return h if len(h) <= 7 else h[:6] + "…"


def render(scene: dict, scale: int = 1, crop: tuple | None = None, frame: int = 0, bubbles: dict | None = None) -> bytes:
    st = statik()
    S = px.sprites()
    tv = px.Tuval(W_PX, H_PX, "#1a1c22", S)
    for sp, x, y in st["tiles"]:
        tv.blit(sp, x, y)
    for sp, x, y in st["back"]:
        tv.blit(sp, x, y)
    for sp, x, y in scene.get("dyn", []):
        tv.blit(sp, x, y)
    acts = sorted(scene["actors"], key=lambda a: a["y"])
    for a in acts:
        if a["state"] == "away":
            continue
        fr = {"work": "sit_work", "talk": "talk", "count": "count", "smoke": "smoke", "wave": "wave", "tray": "tray", "mop": "mop",
              "in": "sit_work", "idle": "sit"}.get(a["state"], "sit")
        if a.get("rota"):
            fr = "tray" if a["id"] == "cayci" else "mop"
        if scene.get("meeting") and a["id"] in MEETING_SPOTS:
            fr = "talk" if a["id"] == "patron" else "idle"
        name = f"ch_{a['kadro']}_{fr}"
        if name not in S:
            name = f"ch_{a['kadro']}_idle"
        tv.blit(name, int(a["x"]), int(a["y"]))
    for sp, x, y in st["front"]:
        name = sp
        if sp.startswith("server_"):
            name = f"server_{(int(sp[-1]) + frame) % 3}"
        tv.blit(name, x, y)
    for a in acts:
        if a["state"] == "away":
            continue
        cx = int(a["x"]) + 16
        sc = 1 if a.get("kucuk") else 2
        x0, y0, w, h = tv.label(cx, int(a["y"]) - (12 if sc == 1 else 18), a["label"], "#f6f3ea", "#1b1a1f", 2, True, sc)
        if a.get("dot"):
            tv.blit(f"icon_dot_{a['dot']}", x0 + w, y0 - 2)
        if a.get("sub"):
            col = "#5ad08a" if str(a["sub"]).startswith("+") else "#ff7b6e" if str(a["sub"]).startswith("-") else "#f6f3ea"
            tv.label(cx, int(a["y"]) - 36, a["sub"], col, "#1b1a1f", 2, True, 2)
        b = (bubbles or {}).get(a["id"]) or a.get("bubble")
        if b:
            _bubble(tv, cx, int(a["y"]) - 40, str(b))
    for lb in scene.get("labels", []):
        tv.label(lb["x"], lb["y"], lb["text"], lb["fg"], lb.get("bg", "#1b1a1f"), 3, False, 2)
    im = tv.image(1)
    if crop:
        im = im.crop(crop)
    if scale != 1:
        from PIL import Image
        im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
    import io
    buf = io.BytesIO()
    im.convert("RGB").save(buf, format="PNG", optimize=False)
    return buf.getvalue()


def _bubble(tv: "px.Tuval", cx: int, y_bottom: int, text: str, maxw: int = 240):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if px.text_width(t) * 2 > maxw and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    lines = lines[:4]
    w = max(px.text_width(ln) for ln in lines) * 2 + 10
    h = len(lines) * (px.FONT_H * 2 + 3) + 7
    x0 = max(2, min(W_PX - w - 2, cx - w // 2))
    y0 = max(2, y_bottom - h - 4)
    tv.rect(x0, y0, w, h, "#fff9e8", "#1b1a1f")
    for i, ln in enumerate(lines):
        tv.text(x0 + 5, y0 + 4 + i * (px.FONT_H * 2 + 3), ln, "#1b1a1f", None, 2)
    tv.rect(cx - 2, y0 + h, 4, 3, "#1b1a1f")
    tv.rect(cx - 1, y0 + h - 1, 2, 3, "#fff9e8")


def room_crop(rid: str, pad: int = 1) -> tuple:
    if rid == "koridor":
        return (0, (KORIDOR["y0"] - 1) * T, W_PX, (KORIDOR["y1"] + 1) * T)
    r = ROOMS[rid]
    return (max(0, (r["x0"] - pad) * T), max(0, (r["y0"]) * T), min(W_PX, (r["x1"] + 1 + pad) * T), min(H_PX, (r["y1"] + 1) * T))


def room_png(scene: dict, rid: str, scale: int = 2, bubbles: dict | None = None) -> bytes:
    return render(scene, scale, room_crop(rid), 0, bubbles)
