"""24 Eki: görsel üretim havuzu makine çapında kaynak kapısına (youtube-classic/_cekirdek/cekirdek/kaynak.py) bağlanır."""
from pathlib import Path

p = Path("etre2/gorsel/izo.py")
b = p.read_bytes(); crlf = b"\r\n" in b; s = b.decode("utf-8").replace("\r\n", "\n")
e = """        eksik = [a for a in isler if not (ONBELLEK / "S2hd" / f"{anahtar(*a, 2, True)}.png").exists()]
        # 24 Eki: makine çapında kaynak yuvası (_cekirdek/kaynak.py, başka oturum) bağlanana dek havuz DOLU çalışmaz:
        # 50'den çok eksik karede paralel havuz yok, kareler aşağıda tek süreçte (yavaş ama hafif) çizilir
        if len(eksik) > 50 and not os.environ.get("ETRE_AGIR_URETIM"):
            isler = []
        else:
            isler = eksik
        # 24 Eki: 16 işçi 16 GB'lık makinede belleği bitirdi (08:54 ~8,5 GB; makine çapında ani kapanmalarla aynı gün)
        # -> en fazla 2 işçi; kareler disk önbelleğinde olduğundan normal yeniden üretimde havuz zaten boş çalışır
        if isler:
            with ProcessPoolExecutor(max_workers=2) as ex:
                list(ex.map(isci_hd, isler, chunksize=8))
"""
y = """        eksik = [a for a in isler if not (ONBELLEK / "S2hd" / f"{anahtar(*a, 2, True)}.png").exists()]
        kay = _kaynak_kapisi()
        # kapı yoksa: 50'den çok eksik karede havuz kurulmaz (kareler aşağıda tek süreçte, yavaş ama hafif çizilir)
        isler = [] if (kay is None and len(eksik) > 50 and not os.environ.get("ETRE_AGIR_URETIM")) else eksik
        # 24 Eki: 16 işçi 16 GB'lık makinede belleği bitirdi (08:54 ~8,5 GB; makine çapında ani kapanmalarla aynı gün)
        # -> en fazla 2 işçi; havuz kapının İÇİNDE kurulur (işçiler aynı iş nesnesinde: ortak bellek tavanı, BELOW_NORMAL,
        # makine çapında tek ağır-CPU yuvası). Ölçüm: işçi ~0,65 GB özel bellek -> 2 işçi + ana süreç ~2,5 GB, bildirilen 3.
        if isler:
            kapi = kay.is_("agir_cpu", bellek_gb=3, ad="etre hd gorsel") if kay else contextlib.nullcontext()
            with kapi:
                with ProcessPoolExecutor(max_workers=2) as ex:
                    list(ex.map(isci_hd, isler, chunksize=8))
"""
assert s.count(e) == 1, "havuz bloğu"
s = s.replace(e, y)
e2 = "def uret_hd(p: dict, hedef: Path, kaydet, yaz, paralel: bool = False) -> dict:"
y2 = r'''_KAYNAK_YOL = os.environ.get("ETRE_KAYNAK_YOL", "")   # isteğe bağlı dış kaynak kapısı modülü; boşsa kapalı


def _kaynak_kapisi():
    """Makine çapında kaynak kapısı (youtube-classic/_cekirdek/cekirdek/kaynak.py, kanal oturumunun modülü; yalnız stdlib +
    ctypes). Yoksa ya da yüklenemezse None (EtreV2 tek başına çalışmaya devam eder)."""
    try:
        import sys as _sys
        if _KAYNAK_YOL not in _sys.path:
            _sys.path.append(_KAYNAK_YOL)          # append: kendi paketlerimizi gölgelemesin
        from cekirdek import kaynak
        return kaynak
    except Exception:  # noqa: BLE001
        return None


''' + e2
assert s.count(e2) == 1, "uret_hd"
s = s.replace(e2, y2)
if "\nimport contextlib\n" not in s:
    s = s.replace("import json\n", "import contextlib\nimport json\n", 1)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("tamam")
