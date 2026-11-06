import os
import json
import shutil
import sqlite3
from datetime import datetime
import logging

class SistemMotoru:
    @staticmethod
    def _durum_kaydet(db_yolu, anahtar, deger):
        try:
            conn = sqlite3.connect(db_yolu, timeout=30.0)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sistem_durum_kayitlari (
                    anahtar TEXT PRIMARY KEY,
                    deger TEXT,
                    guncellenme_tarihi TEXT NOT NULL
                )
            """)
            conn.execute(
                "INSERT OR REPLACE INTO sistem_durum_kayitlari (anahtar, deger, guncellenme_tarihi) VALUES (?, ?, ?)",
                (anahtar, str(deger), datetime.now().isoformat(timespec="seconds")),
            )
            conn.commit()
            conn.close()
        except Exception as e:
            logging.warning(f"Sistem durumu kaydedilemedi ({anahtar}): {e}")

    @staticmethod
    def klasorleri_ve_yollari_hazirla():
        """Programın ihtiyaç duyduğu tüm ana klasörleri oluşturur ve dosya yollarını döndürür."""
        ana_klasor = os.path.join(os.path.expanduser("~"), "YoklamaOtomasyonuVerileri")
        yollar = {
            "ANA": ana_klasor,
            "YEDEK": os.path.join(ana_klasor, "Yedekler"),
            "PDF": os.path.join(ana_klasor, "PDF_Ciktilari"),
            "MEB_LOGO": os.path.join(ana_klasor, "Logolar", "MEB"),
            "OKUL_LOGO": os.path.join(ana_klasor, "Logolar", "Okul"),
            "DB": os.path.join(ana_klasor, "yoklama_veritabani.db"),
            "AYARLAR": os.path.join(ana_klasor, "yoklama_ayarlar.json"),
            "BAGLANTI_AYARLARI": os.path.join(ana_klasor, "baglanti_ayarlari.json"),
            "LOG": os.path.join(ana_klasor, "sistem_hatalari.log")
        }
        
        # Klasörleri fiziksel olarak oluştur
        klasor_listesi = [yollar["ANA"], yollar["YEDEK"], yollar["PDF"], os.path.join(ana_klasor, "Logolar"), yollar["MEB_LOGO"], yollar["OKUL_LOGO"]]
        for k in klasor_listesi:
            if not os.path.exists(k):
                try: os.makedirs(k)
                except Exception as e: logging.error(f"Klasor olusturulamadi {k}: {e}")
                
        return yollar

    @staticmethod
    def ayarlari_yukle(ayar_dosyasi):
        """JSON dosyasından ayarları RAM'e çeker."""
        if os.path.exists(ayar_dosyasi):
            try:
                with open(ayar_dosyasi, 'r', encoding='utf-8') as f: return json.load(f)
            except Exception as e:
                logging.error(f"ayarlari_yukle hatasi: {e}")
        return {}

    @staticmethod
    def ayarlari_kaydet(ayar_dosyasi, ayarlar):
        """Ayarları JSON dosyasına yazar."""
        try:
            with open(ayar_dosyasi, 'w', encoding='utf-8') as f: json.dump(ayarlar, f, ensure_ascii=False, indent=4)
        except Exception as e:
            logging.error(f"ayarlari_kaydet hatasi: {e}")

    @staticmethod
    def baglanti_ayarlarini_al(yol=None):
        """İstemci/Sunucu bağlantı ayarlarını okur."""
        dosya = yol or os.path.join(os.path.expanduser("~"), "YoklamaOtomasyonuVerileri", "baglanti_ayarlari.json")
        if os.path.exists(dosya):
            try:
                with open(dosya, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logging.error(f"baglanti_ayarlari okunamadi: {e}")
        return {"mod": "otomatik", "sunucu_adresi": ""}

    @staticmethod
    def baglanti_ayarlarini_kaydet(ayarlar, yol=None):
        """İstemci/Sunucu bağlantı ayarlarını kaydeder."""
        dosya = yol or os.path.join(os.path.expanduser("~"), "YoklamaOtomasyonuVerileri", "baglanti_ayarlari.json")
        try:
            with open(dosya, "w", encoding="utf-8") as f:
                json.dump(ayarlar, f, ensure_ascii=False, indent=4)
            return True
        except Exception as e:
            logging.error(f"baglanti_ayarlari kaydedilemedi: {e}")
            return False

    @staticmethod
    def yedek_al(db_yolu, ayarlar, varsayilan_yedek_klasoru):
        """Veritabanını SQLite Online Backup API ile WAL checkpoint yaparak kilitlenmeden, eksiksiz yedekler."""
        try:
            hedef_klasor = ayarlar.get("yedek_kayit_klasoru", varsayilan_yedek_klasoru)
            if not os.path.exists(hedef_klasor): os.makedirs(hedef_klasor)
            
            zaman = datetime.now().strftime("%Y%m%d_%H%M%S")
            hedef_dosya = os.path.join(hedef_klasor, f"veritabani_yedek_{zaman}.db")
            
            # 1. SQLite Online Backup API ile canlı, tutarlı ve eksiksiz yedekleme
            if os.path.exists(db_yolu):
                kaynak_conn = sqlite3.connect(db_yolu, timeout=30.0)
                try:
                    kaynak_conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
                except Exception as pe:
                    logging.warning(f"Yedekleme öncesi WAL checkpoint uyarısı: {pe}")
                    
                yedek_conn = sqlite3.connect(hedef_dosya)
                with yedek_conn:
                    kaynak_conn.backup(yedek_conn)
                yedek_conn.close()
                kaynak_conn.close()
            else:
                return False, f"Veritabanı dosyası bulunamadı: {db_yolu}"
            
            # 2. Ayarları da eşzamanlı yedekle
            ayarlar_yolu = os.path.join(os.path.dirname(db_yolu), "yoklama_ayarlar.json")
            if os.path.exists(ayarlar_yolu):
                hedef_ayarlar_dosya = os.path.join(hedef_klasor, f"ayarlar_yedek_{zaman}.json")
                shutil.copy(ayarlar_yolu, hedef_ayarlar_dosya)
            
            # 3. Yedek aldıktan sonra eski yedek temizleyicisini çalıştır
            SistemMotoru.eski_yedekleri_temizle(ayarlar, varsayilan_yedek_klasoru)
            SistemMotoru._durum_kaydet(db_yolu, "son_basarili_yedek", hedef_dosya)
            return True, ""
        except Exception as e:
            if db_yolu and os.path.exists(db_yolu):
                SistemMotoru._durum_kaydet(db_yolu, "son_yedek_hatasi", str(e))
            logging.error(f"SistemMotoru.yedek_al hatası: {e}")
            return False, str(e)

    @staticmethod
    def yedekleri_listele(ayarlar, varsayilan_yedek_klasoru):
        """Yedek klasöründeki .db dosyalarını (en yeniden en eskiye) listeler."""
        hedef_klasor = ayarlar.get("yedek_kayit_klasoru", varsayilan_yedek_klasoru)
        if not os.path.exists(hedef_klasor):
            return []
        sonuc = []
        for dosya in os.listdir(hedef_klasor):
            if dosya.startswith("veritabani_yedek_") and dosya.endswith(".db"):
                tam_yol = os.path.join(hedef_klasor, dosya)
                try:
                    mtime = os.path.getmtime(tam_yol)
                    sonuc.append({
                        "dosya_adi": dosya,
                        "tarih": datetime.fromtimestamp(mtime).strftime("%d/%m/%Y %H:%M"),
                        "boyut_kb": round(os.path.getsize(tam_yol) / 1024, 1)
                    })
                except Exception as e:
                    logging.error(f"yedekleri_listele dosya okuma hatasi {dosya}: {e}")
        sonuc.sort(key=lambda x: x["tarih"], reverse=True)
        return sonuc

    @staticmethod
    def eski_yedekleri_temizle(ayarlar, varsayilan_yedek_klasoru):
        """Kullanıcının belirlediği gün sayısından eski yedek dosyalarını siler."""
        sure_secimi = ayarlar.get("yedek_silme_suresi", "1 Ay Sonra")
        if sure_secimi == "Asla Silme": return
        
        limit_map = {"1 Hafta Sonra": 7, "1 Ay Sonra": 30, "3 Ay Sonra": 90, "6 Ay Sonra": 180, "1 Yıl Sonra": 365}
        limit_gun = limit_map.get(sure_secimi, 30)
        
        hedef_klasor = ayarlar.get("yedek_kayit_klasoru", varsayilan_yedek_klasoru)
        if not os.path.exists(hedef_klasor): return
        
        su_an = datetime.now()
        for dosya in os.listdir(hedef_klasor):
            if dosya.startswith("veritabani_yedek_") and dosya.endswith(".db"):
                dosya_yolu = os.path.join(hedef_klasor, dosya)
                try:
                    # Dosyanın oluşturulma zamanını kontrol et, eskiyse imha et
                    mtime = os.path.getmtime(dosya_yolu)
                    if (su_an - datetime.fromtimestamp(mtime)).days > limit_gun:
                        os.remove(dosya_yolu)
                        # Ayar yedeğini de sil
                        z_etiket = dosya.replace("veritabani_yedek_", "").replace(".db", "")
                        a_yol = os.path.join(hedef_klasor, f"ayarlar_yedek_{z_etiket}.json")
                        if os.path.exists(a_yol):
                            try: os.remove(a_yol)
                            except: pass
                except Exception as e:
                    logging.error(f"eski_yedekleri_temizle dosya silme hatasi {dosya_yolu}: {e}")
