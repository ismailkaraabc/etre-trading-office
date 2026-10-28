from pathlib import Path
p = Path("etre2/motor.py")
b = p.read_bytes(); crlf = b"\r\n" in b; s = b.decode("utf-8").replace("\r\n", "\n")
eski = '''        son = float(self.db.meta(f"dongu_son:{ad}") or 0)
        bekle = max(ilk, a - (time.time() - son)) if son else ilk
'''
yeni = '''        son = float(self.db.meta(f"dongu_son:{ad}") or 0)
        if not son:
            # 24 Eki: hiç çalışmamış iş için plan da kalıcı (yoksa her yeniden başlatma 'ilk' sayacını sıfırlıyordu:
            # 15 dk'dan sık başlatmada bakım hiç çalışmadı)
            son = time.time() - a + ilk
            self.db.meta_yaz(f"dongu_son:{ad}", son)
        # vadesi geçmişse açılışta ilk/4 beklenir (eski max(ilk, ...) sık başlatmada işi sürekli erteliyordu)
        bekle = max(ilk / 4, a - (time.time() - son))
'''
assert eski in s
s = s.replace(eski, yeni)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("tamam")
