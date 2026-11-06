import sqlite3
import threading
import logging
import hashlib
import secrets
import os
from datetime import datetime

def sifre_hashle(sifre: str, salt: str = None) -> tuple[str, str]:
    if not salt:
        salt = secrets.token_hex(16)
    hash_obj = hashlib.pbkdf2_hmac("sha256", sifre.encode("utf-8"), salt.encode("utf-8"), 100000)
    return hash_obj.hex(), salt

def sifre_dogrula(sifre: str, sifre_hash: str, salt: str) -> bool:
    try:
        yeni_hash, _ = sifre_hashle(sifre, salt)
        return secrets.compare_digest(yeni_hash, sifre_hash)
    except Exception:
        return False

class VeritabaniYoneticisi:
    def __init__(self, db_yolu):
        self.db_yolu = db_yolu
        self._local = threading.local()
        self._son_snapshot = None
        # Veritabanı dosyası ve tabloları ilk açılışta bir kez oluşturulur.
        self._init_db()

    def _init_db(self):
        bellek_veritabani = self.db_yolu == ":memory:"
        conn = self.conn if bellek_veritabani else sqlite3.connect(self.db_yolu, timeout=30.0)
        cursor = conn.cursor()
        if not bellek_veritabani:
            try:
                cursor.execute("PRAGMA journal_mode=WAL;")
                cursor.execute("PRAGMA synchronous=NORMAL;")
            except Exception as pe:
                logging.warning(f"WAL modu ayarlanamadı: {pe}")

        cursor.execute("CREATE TABLE IF NOT EXISTS ogrenciler (no TEXT, ad_soyad TEXT, sube TEXT)")
        cursor.execute("CREATE TABLE IF NOT EXISTS devamsizliklar (id TEXT, no TEXT, tarih TEXT, tur TEXT, gun TEXT, secili INTEGER)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_ogrenci_no ON ogrenciler (no)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_ogrenci_sube ON ogrenciler (sube)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_devamsizlik_no ON devamsizliklar (no)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_devamsizlik_tarih ON devamsizliklar (tarih)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_devamsizlik_tur ON devamsizliklar (tur)")
        cursor.execute("CREATE TABLE IF NOT EXISTS personel (id INTEGER PRIMARY KEY AUTOINCREMENT, ad_soyad TEXT, tc_no TEXT, unvan TEXT, brans TEXT, gorev TEXT, grup TEXT, il_ilce TEXT, kurum_adi TEXT, kurum_kodu TEXT, kurumda_baslama TEXT, kariyer TEXT, kademe_derece TEXT, ogrenim_durumu TEXT, cinsiyet TEXT, kan_grubu TEXT, dogum_tarihi TEXT, goreve_baslama TEXT, olagan_terfi_tarihi TEXT DEFAULT '', kurum_sicil_no TEXT, emekli_sicil_no TEXT, arsiv_no TEXT, telefon TEXT, eposta TEXT, notlar TEXT, aktif INTEGER DEFAULT 1)")
        cursor.execute("CREATE TABLE IF NOT EXISTS saglik_raporlari (id INTEGER PRIMARY KEY AUTOINCREMENT, personel_ad TEXT, baslangic_tarihi TEXT, bitis_tarihi TEXT, gun_sayisi INTEGER, aciklama TEXT, izin_turu TEXT DEFAULT 'SAĞLIK', mevzuat_maddesi TEXT DEFAULT '', belge_no TEXT DEFAULT '', izin_adresi TEXT DEFAULT '', rapor_turu TEXT DEFAULT '')")
        cursor.execute("CREATE TABLE IF NOT EXISTS personel_rapor_kesinti (personel_ad TEXT PRIMARY KEY, onceden_kesilen_gun INTEGER)")
        
        personel_kolonlar = [
            ("tc_no", "TEXT"),
            ("unvan", "TEXT"),
            ("il_ilce", "TEXT"),
            ("kurum_adi", "TEXT"),
            ("kurum_kodu", "TEXT"),
            ("kurumda_baslama", "TEXT"),
            ("kariyer", "TEXT"),
            ("kademe_derece", "TEXT"),
            ("ogrenim_durumu", "TEXT"),
            ("cinsiyet", "TEXT"),
            ("kan_grubu", "TEXT"),
            ("dogum_tarihi", "TEXT"),
            ("goreve_baslama", "TEXT"),
            ("olagan_terfi_tarihi", "TEXT DEFAULT ''"),
            ("kurum_sicil_no", "TEXT"),
            ("emekli_sicil_no", "TEXT"),
            ("arsiv_no", "TEXT"),
            ("telefon", "TEXT"),
            ("eposta", "TEXT"),
            ("notlar", "TEXT"),
            ("aktif", "INTEGER DEFAULT 1")
        ]
        for col_name, col_type in personel_kolonlar:
            try:
                cursor.execute(f"ALTER TABLE personel ADD COLUMN {col_name} {col_type}")
            except sqlite3.OperationalError:
                pass

        saglik_kolonlar = [
            ("izin_turu", "TEXT DEFAULT 'SAĞLIK'"),
            ("mevzuat_maddesi", "TEXT DEFAULT ''"),
            ("belge_no", "TEXT DEFAULT ''"),
            ("izin_adresi", "TEXT DEFAULT ''"),
            ("rapor_turu", "TEXT DEFAULT ''")
        ]
        for col_name, col_type in saglik_kolonlar:
            try:
                cursor.execute(f"ALTER TABLE saglik_raporlari ADD COLUMN {col_name} {col_type}")
            except sqlite3.OperationalError:
                pass
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_saglik_personel ON saglik_raporlari (personel_ad)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_saglik_baslangic ON saglik_raporlari (baslangic_tarihi)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_personel_ad ON personel (ad_soyad)")
        cursor.execute("CREATE TABLE IF NOT EXISTS uretilen_evraklar (id INTEGER PRIMARY KEY AUTOINCREMENT, tur TEXT, personel_ad TEXT, brans TEXT, tarih TEXT)")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tebligat_kayitlari (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                olusturma_tarihi TEXT,
                kurum TEXT,
                sayi TEXT,
                evrak_tarihi TEXT,
                konu TEXT,
                teblig_turu TEXT,
                teblig_eden TEXT,
                teblig_edilenler TEXT,
                kisi_sayisi INTEGER,
                dosya_yolu TEXT
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tebligat_tarih ON tebligat_kayitlari (olusturma_tarihi)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tebligat_tur ON tebligat_kayitlari (teblig_turu)")
        cursor.execute("CREATE TABLE IF NOT EXISTS devamsizlik_mektup_takip (ogrenci_no TEXT, esik_turu TEXT, gonderildi INTEGER DEFAULT 0, gonderilme_tarihi TEXT, PRIMARY KEY (ogrenci_no, esik_turu))")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_mektup_esik ON devamsizlik_mektup_takip (esik_turu)")

        # Kullanıcılar, Oturumlar ve Denetim Kayıtları
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS kullanicilar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                personel_id INTEGER,
                kullanici_adi TEXT UNIQUE,
                sifre_hash TEXT,
                salt TEXT,
                ad_soyad TEXT,
                unvan TEXT,
                rol TEXT DEFAULT 'MEMUR',
                izinler TEXT,
                super_admin_mi INTEGER DEFAULT 0,
                aktif INTEGER DEFAULT 1,
                son_giris TEXT,
                son_islem TEXT
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_kullanici_adi ON kullanicilar (kullanici_adi)")

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS kullanici_oturumlar (
                token TEXT PRIMARY KEY,
                kullanici_id INTEGER,
                ip_adresi TEXT,
                cihaz_bilgisi TEXT,
                beni_hatirla INTEGER DEFAULT 0,
                olusturma_tarihi TEXT,
                son_aktivite TEXT,
                gecerlilik_tarihi TEXT
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_oturum_kullanici ON kullanici_oturumlar (kullanici_id)")

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS islem_denetim_kayitlari (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kullanici_id INTEGER,
                kullanici_adi TEXT,
                ad_soyad TEXT,
                modul TEXT,
                islem TEXT,
                detay TEXT,
                ip_adresi TEXT,
                tarih TEXT
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_denetim_tarih ON islem_denetim_kayitlari (tarih)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_denetim_kullanici ON islem_denetim_kayitlari (kullanici_adi)")
        
        self._migrasyonlari_uygula(conn, cursor, bellek_veritabani)
            
        conn.commit()
        if not bellek_veritabani:
            conn.close()

    def _migrasyonlari_uygula(self, conn, cursor, bellek_veritabani):
        cursor.execute("PRAGMA user_version")
        mevcut_surumu = cursor.fetchone()[0]
        hedef_surumu = 2
        if mevcut_surumu >= hedef_surumu:
            return

        if mevcut_surumu > 0 and not bellek_veritabani:
            self._migrasyon_oncesi_yedek_al()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sistem_migrasyonlari (
                surum INTEGER PRIMARY KEY,
                uygulama_tarihi TEXT NOT NULL
            )
        """)
        if mevcut_surumu < 2:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sistem_durum_kayitlari (
                    anahtar TEXT PRIMARY KEY,
                    deger TEXT,
                    guncellenme_tarihi TEXT NOT NULL
                )
            """)
            cursor.execute(
                "INSERT OR REPLACE INTO sistem_migrasyonlari (surum, uygulama_tarihi) VALUES (?, ?)",
                (2, datetime.now().isoformat(timespec="seconds")),
            )
        cursor.execute(f"PRAGMA user_version = {hedef_surumu}")

    def _migrasyon_oncesi_yedek_al(self):
        klasor = os.path.join(os.path.dirname(self.db_yolu), "migrasyon_yedekleri")
        os.makedirs(klasor, exist_ok=True)
        etiket = datetime.now().strftime("%Y%m%d_%H%M%S")
        hedef = os.path.join(klasor, f"db_oncesi_{etiket}.db")
        kaynak = sqlite3.connect(self.db_yolu, timeout=30.0)
        yedek = sqlite3.connect(hedef)
        try:
            kaynak.backup(yedek)
            yedek.commit()
        finally:
            yedek.close()
            kaynak.close()

    @property
    def conn(self):
        if not hasattr(self._local, "conn"):
            c = sqlite3.connect(self.db_yolu, timeout=30.0, check_same_thread=False)
            try:
                c.execute("PRAGMA busy_timeout=30000;")
                if self.db_yolu != ":memory:":
                    c.execute("PRAGMA journal_mode=WAL;")
                    c.execute("PRAGMA synchronous=NORMAL;")
            except Exception as pe:
                logging.warning(f"Bağlantı pragma ayarlanamadı: {pe}")
            self._local.conn = c
        return self._local.conn

    @property
    def cursor(self):
        if not hasattr(self._local, "cursor"):
            self._local.cursor = self.conn.cursor()
        return self._local.cursor

    def baglan_ve_hazirla(self):
        # Geriye dönük uyumluluk
        pass

    def yukle(self):
        # RAM'e çekilecek verileri listeler halinde hızlıca döndürür
        try:
            self.cursor.execute("SELECT no, ad_soyad, sube FROM ogrenciler")
            ogrenciler = [{'no': r[0], 'ad_soyad': r[1], 'sube': r[2]} for r in self.cursor.fetchall()]
            
            self.cursor.execute("SELECT id, no, tarih, tur, gun, secili FROM devamsizliklar")
            devamsizliklar = [{'id': r[0], 'no': r[1], 'tarih': r[2], 'tur': r[3], 'gun': r[4], 'secili': False} for r in self.cursor.fetchall()]
            return ogrenciler, devamsizliklar
        except Exception as e:
            logging.error(f"Veritabanı okuma hatası: {e}")
            return [], []

    def kaydet(self, ogrenciler, devamsizliklar, snapshot_al=True):
        # Toplu işlem modu (Transaction Motoru)
        try:
            if snapshot_al:
                mevcut_ogr, mevcut_dev = self.yukle()
                if mevcut_ogr or mevcut_dev:
                    self._son_snapshot = (mevcut_ogr, mevcut_dev)
                    
            self.cursor.execute("BEGIN TRANSACTION")
            
            self.cursor.execute("DELETE FROM ogrenciler")
            self.cursor.executemany("INSERT INTO ogrenciler VALUES (?, ?, ?)", [(o['no'], o['ad_soyad'], o['sube']) for o in ogrenciler])
            
            self.cursor.execute("DELETE FROM devamsizliklar")
            kalici_kayitlar = [(d['id'], d['no'], d['tarih'], d['tur'], d['gun'], 1 if d.get('secili') else 0) for d in devamsizliklar]
            self.cursor.executemany("INSERT INTO devamsizliklar VALUES (?, ?, ?, ?, ?, ?)", kalici_kayitlar)
            
            self.conn.commit()
            return True, ""
        except Exception as e:
            self.conn.rollback()
            logging.error(f"Veritabanı kaydetme hatası: {e}")
            return False, str(e)

    def son_islemi_geri_al(self):
        """Son yapılan kaydet işlemini geri alarak bir önceki veritabanı durumuna döner."""
        if not self._son_snapshot:
            return False, "Geri alınabilecek önceki bir işlem bulunamadı."
        onceki_ogrenciler, onceki_devamsizliklar = self._son_snapshot
        self._son_snapshot = None
        return self.kaydet(onceki_ogrenciler, onceki_devamsizliklar, snapshot_al=False)

    def yedekle(self, hedef_yol=None):
        """SQLite Online Backup API kullanarak veritabanını kilitlenmeden canlı yedekler."""
        if self.db_yolu == ":memory:":
            return False, "Bellek veritabanı yedeklenemez."
        try:
            import os, datetime
            if not hedef_yol:
                yedek_dizin = os.path.join(os.path.dirname(self.db_yolu) or ".", "yedekler")
                os.makedirs(yedek_dizin, exist_ok=True)
                zaman_damgasi = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                hedef_yol = os.path.join(yedek_dizin, f"okul_veritabani_oto_yedek_{zaman_damgasi}.db")
            
            yedek_conn = sqlite3.connect(hedef_yol)
            with yedek_conn:
                self.conn.backup(yedek_conn)
            yedek_conn.close()
            return True, hedef_yol
        except Exception as e:
            logging.error(f"Canlı SQLite yedekleme hatası: {e}")
            return False, str(e)

    def mektup_durumlari_getir(self, esik_turu=None):
        try:
            if esik_turu:
                self.cursor.execute("SELECT ogrenci_no, esik_turu, gonderildi, gonderilme_tarihi FROM devamsizlik_mektup_takip WHERE esik_turu = ?", (str(esik_turu),))
            else:
                self.cursor.execute("SELECT ogrenci_no, esik_turu, gonderildi, gonderilme_tarihi FROM devamsizlik_mektup_takip")
            sonuclar = {}
            for r in self.cursor.fetchall():
                key = (str(r[0]).strip(), str(r[1]).strip())
                sonuclar[key] = {
                    "gonderildi": bool(r[2]),
                    "tarih": r[3] or ""
                }
            return sonuclar
        except Exception as e:
            logging.error(f"Mektup durumları okuma hatası: {e}")
            return {}

    def mektup_durumu_kaydet(self, ogrenci_no, esik_turu, gonderildi, tarih=None):
        try:
            import datetime
            if tarih is None:
                tarih = datetime.datetime.now().strftime("%d.%m.%Y %H:%M") if gonderildi else ""
            val_gonderildi = 1 if gonderildi else 0
            self.cursor.execute("""
                INSERT INTO devamsizlik_mektup_takip (ogrenci_no, esik_turu, gonderildi, gonderilme_tarihi)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(ogrenci_no, esik_turu) DO UPDATE SET 
                    gonderildi=excluded.gonderildi,
                    gonderilme_tarihi=excluded.gonderilme_tarihi
            """, (str(ogrenci_no).strip(), str(esik_turu).strip(), val_gonderildi, tarih))
            self.conn.commit()
            return True, ""
        except Exception as e:
            logging.error(f"Mektup durumu kaydetme hatası: {e}")
            return False, str(e)

    def mektup_durumu_toplu_kaydet(self, ogrenci_nolar, esik_turu, gonderildi, tarih=None):
        try:
            import datetime
            if tarih is None:
                tarih = datetime.datetime.now().strftime("%d.%m.%Y %H:%M") if gonderildi else ""
            val_gonderildi = 1 if gonderildi else 0
            kayitlar = [(str(no).strip(), str(esik_turu).strip(), val_gonderildi, tarih) for no in ogrenci_nolar]
            self.cursor.executemany("""
                INSERT INTO devamsizlik_mektup_takip (ogrenci_no, esik_turu, gonderildi, gonderilme_tarihi)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(ogrenci_no, esik_turu) DO UPDATE SET 
                    gonderildi=excluded.gonderildi,
                    gonderilme_tarihi=excluded.gonderilme_tarihi
            """, kayitlar)
            self.conn.commit()
            return True, ""
        except Exception as e:
            logging.error(f"Toplu mektup durumu kaydetme hatası: {e}")
            return False, str(e)

    def sifirla(self):
        # Tüm tabloları temizler
        self.cursor.execute("DELETE FROM ogrenciler")
        self.cursor.execute("DELETE FROM devamsizliklar")
        self.cursor.execute("DELETE FROM uretilen_evraklar")
        self.cursor.execute("DELETE FROM devamsizlik_mektup_takip")
        self.conn.commit()

    def kapat(self):
        # Kapanışta bağlantıyı güvenle keser
        if hasattr(self._local, "conn"):
            self._local.conn.close()
            del self._local.conn
            if hasattr(self._local, "cursor"):
                del self._local.cursor
