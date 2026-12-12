"""Piksel sanat: v1 yazı tipi (piksel.py) ve v3 atlas (piksel3.py): sprite sayıları, karakter boyutları, kareler, tuval yazısı."""
import io

from _ortak import check, bitir
from etre import piksel, piksel3

for ch, rows in piksel.FONT.items():
    check(f"glif {ch!r} 5x7", len(rows) == 7 and all(len(r) == 5 for r in rows))
check("Türkçe harfler fontta", all(c in piksel.FONT for c in "ÇĞİÖŞÜ…−"))
check("font_text büyük harf (i -> İ)", piksel.font_text("işlem") == "İŞLEM")
check("text_width", piksel.text_width("AB") == 2 * piksel.FONT_ADV - 1 and piksel.text_width("") == 0)

S = piksel3.sprites()
check("v3 sprite sayısı ≥ 600", len(S) >= 600)
check("karakterler 32x48", all(S[f"ch_{k}_idle"].size == (32, 48) for k in piksel3.KADRO))
check("temel kareler her karakterde", all(f"ch_{k}_{f}" in S for k in piksel3.KADRO for f in piksel3.ROLE_FRAMES.get(k, piksel3.BASE_FRAMES)))
check("rol kareleri", all(f"ch_{k}_{f}" in S for k, fr in piksel3.ROLE_FRAMES.items() for f in fr))
check("karo eşyaları 32 katı", all(S[n].width % 32 == 0 for n in S if n.startswith(("floor_", "wall_", "desk"))))
check("zemin türleri", all(f"floor_{f}" in S for f in ("wood", "parquet", "marble", "lux", "carpet_r", "tile", "lab", "dark", "stone", "runner")))
check("nakit seviyeleri 0-6", all(f"cash_{i}" in S for i in range(7)) and S["cash_0"].getbbox() is None and S["cash_6"].getbbox() is not None)
check("evrak seviyeleri", S["papers_0"].getbbox() is None and S["papers_3"].getbbox() is not None)
# renk yardımcıları
check("sh koyulaştırır / açar", piksel3.sh("#808080", 0.5) == "#404040" and piksel3.sh("#808080", 1.5) == "#c0c0c0")
check("mix orta", piksel3.mix("#000000", "#ffffff", 0.5) == "#7f7f7f")
# tuval
tv = piksel3.Tuval(200, 100, "#000000", S)
w = tv.text(4, 4, "Etre Ofis", "#ffffff", None, 2)
check("tuval yazı genişliği 2x", w == piksel.text_width("ETRE OFİS") * 2)
tv.blit("ch_patron_idle", 100, 20)
tv.label(60, 60, "ETİKET", "#000000", "#ffffff")
png = tv.png(1)
check("tuval png", png[:8] == b"\x89PNG\r\n\x1a\n")
from PIL import Image
im = Image.open(io.BytesIO(png))
check("tuval boyutu", im.size == (200, 100))
check("karakter çizildi (saydam değil)", im.getpixel((116, 40)) != (0, 0, 0))
# karakter üretici: özel spec
k = piksel3.karakter(dict(skin="d", hair="blonde", hair_style="long", top="dress", top_c="#b7362b", glasses=True, lipstick=True), "wave")
check("özel karakter 32x48", k.im.size == (32, 48) and k.im.getbbox() is not None)
k2 = piksel3.karakter(dict(skin="a", hair_style="cap", cap_c="#ff0000", top="hoodie", top_c="#333333"), "walk2")
check("walk2 karesi farklı", k2.im.tobytes() != piksel3.karakter(dict(skin="a", hair_style="cap", cap_c="#ff0000", top="hoodie", top_c="#333333"), "walk1").im.tobytes())
# atlas paketleme
sheet, frames = piksel3.pack_atlas({"a": S["desk_exec"], "b": S["ch_patron_idle"], "c": S["icon_coin"]}, 128)
check("pack_atlas çerçeveler ve taşma yok", set(frames) == {"a", "b", "c"} and all(x + w <= 128 for x, y, w, h in frames.values()) and sheet.width == 128)
bitir()
