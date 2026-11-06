import os
import sys
import json
import time
import glob
import socket
import ctypes
import logging
import threading
import multiprocessing
import urllib.request
from pathlib import Path

import webview
import uvicorn
from loglama import JsonLogFormatter, donen_log_handler

# ─────────────────────────────────────────────
# 1. LOGGING AYARI
# ─────────────────────────────────────────────
def logging_ayarla() -> None:
    """Konsol ve dosya handler'larıyla logging'i başlatır.
    LOG_LEVEL ortam değişkeni ile seviye ayarlanabilir:
        set LOG_LEVEL=DEBUG   → ayrıntılı çıktı
        set LOG_LEVEL=WARNING → yalnızca uyarılar
    Varsayılan: INFO
    """
    seviye_adi = os.environ.get("LOG_LEVEL", "INFO").upper()
    seviye = getattr(logging, seviye_adi, logging.INFO)
    logging.basicConfig(
        level=seviye,
        handlers=[
            donen_log_handler(),
            logging.StreamHandler(),
        ]
    )
    for handler in logging.getLogger().handlers:
        handler.setFormatter(JsonLogFormatter())
    logging.info(f"Logging başlatıldı (seviye={seviye_adi})")

logging_ayarla()

# Beklenmedik çöküşleri derlenmiş modda crash.log'a yönlendir
if getattr(sys, 'frozen', False):
    try:
        sys.stderr = open('crash.log', 'w', encoding='utf-8')
        sys.stdout = open('crash.log', 'a', encoding='utf-8')
    except Exception as ex:
        logging.warning(f"crash.log açılamadı: {ex}")

# Windows görev çubuğu gruplama kimliği
try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('adanetizen.otoyoklama.v2')
except Exception:
    pass

# ─────────────────────────────────────────────
# 2. KAYNAK YOLU
# ─────────────────────────────────────────────
def resource_path(relative_path: str) -> str:
    """PyInstaller paketiyle çalışırken sys._MEIPASS'ı, geliştirme ortamında
    ise bu dosyanın bulunduğu klasörü temel alarak mutlak yol döndürür.
    os.path.abspath('.') yerine __file__ kullanmak çalışma dizinine bağımlılığı kaldırır.
    """
    try:
        base = Path(sys._MEIPASS)
    except AttributeError:
        base = Path(__file__).parent
    return str(base / relative_path)


# ─────────────────────────────────────────────
# 3. UYGULAMA SABİTLERİ
# ─────────────────────────────────────────────
from api import app
from sistem_motoru import SistemMotoru

_yollar = SistemMotoru.klasorleri_ve_yollari_hazirla()
PENCERE_DOSYASI = os.path.join(_yollar["ANA"], "pencere_durumu.json")
VARSAYILAN_DURUM = {"width": 1280, "height": 800, "x": None, "y": None, "maximized": False}

# Sunucu referansları (graceful shutdown için)
_sunucu: uvicorn.Server | None = None
_sunucu_thread: threading.Thread | None = None

# Pencere durumu takibi
_son_durum = {"maximized": False}


# ─────────────────────────────────────────────
# 4. YARDIMCI FONKSİYONLAR
# ─────────────────────────────────────────────
def pencere_durumu_yukle() -> dict:
    """Daha önce kaydedilmiş pencere durumunu okur.
    Bozuk veya mantıksız değerlerde güvenli varsayılana döner.
    """
    try:
        with open(PENCERE_DOSYASI, "r", encoding="utf-8") as f:
            durum = json.load(f)

        genislik  = durum.get("width",     VARSAYILAN_DURUM["width"])
        yukseklik = durum.get("height",    VARSAYILAN_DURUM["height"])
        x         = durum.get("x")
        y         = durum.get("y")
        maximized = bool(durum.get("maximized", False))

        if not (400 <= genislik  <= 6000): genislik  = VARSAYILAN_DURUM["width"]
        if not (300 <= yukseklik <= 4000): yukseklik = VARSAYILAN_DURUM["height"]

        # Ekran dışı veya geçersiz konum → işletim sistemine bırak
        if x is None or y is None or x < -50 or y < -50 or x > 10000 or y > 10000:
            x, y = None, None

        return {"width": genislik, "height": yukseklik, "x": x, "y": y, "maximized": maximized}
    except Exception as e:
        logging.error(f"pencere_durumu_yukle hatasi: {e}")
        return dict(VARSAYILAN_DURUM)


def pencere_durumu_kaydet(pencere) -> None:
    """Program kapanırken son pencere durumunu diske yazar."""
    try:
        durum = {
            "width":     pencere.width,
            "height":    pencere.height,
            "x":         pencere.x,
            "y":         pencere.y,
            "maximized": _son_durum["maximized"],
        }
        with open(PENCERE_DOSYASI, "w", encoding="utf-8") as f:
            json.dump(durum, f)
    except Exception as e:
        logging.error(f"pencere_durumu_kaydet hatasi: {e}")
        # Kaydetme başarısız olursa program kapanışını asla engellemesin


def port_dinleniyor_mu(host: str, port: int) -> bool:
    """Verilen host:port çiftine TCP bağlantısı açılıp açılmadığını test eder."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def api_zaten_calisiyor_mu() -> bool:
    """8000 portunda *kendi* API'mizin yanıt verip vermediğini kontrol eder.
    'Bağlantı reddedildi' ile 'farklı bir uygulama yanıt verdi' durumlarını
    ayırt etmek için /ayarlar-getir ucuna istek atılır.
    """
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/ayarlar-getir", timeout=1) as r:
            return r.status == 200
    except urllib.error.URLError:
        # Bağlantı reddedildi veya zaman aşımı → API çalışmıyor
        return False
    except Exception as e:
        logging.debug(f"api_zaten_calisiyor_mu beklenmedik hata: {e}")
        return False


def gecici_dosyalari_temizle() -> None:
    """Önceki çalışmadan kalan geçici dosyaları siler."""
    for desen in ("temp_ogr_*", "temp_dev_*", "temp_personel_*"):
        for dosya in glob.glob(desen):
            try:
                if os.path.isfile(dosya):
                    os.remove(dosya)
            except OSError as e:
                logging.warning(f"Gecici dosya silinemedi ({dosya}): {e}")


# ─────────────────────────────────────────────
# 5. SUNUCU YÖNETİMİ
# ─────────────────────────────────────────────
def sunucuyu_baslat() -> None:
    """FastAPI/Uvicorn sunucusunu bu thread'de çalıştırır.
    Port zaten kullanımdaysa sessizce durur; program çökmez.
    """
    global _sunucu
    try:
        config  = uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="critical")
        _sunucu = uvicorn.Server(config)
        _sunucu.run()
    except Exception as e:
        import traceback
        logging.error(f"sunucuyu_baslat hatasi: {e}")
        logging.error(traceback.format_exc())


def api_sunucusunu_baslat(bekleme_suresi: float = 10.0) -> None:
    """Sunucuyu daemon thread'de başlatır ve hazır olana kadar bekler."""
    global _sunucu_thread

    _sunucu_thread = threading.Thread(
        target=sunucuyu_baslat,
        name="oto-yoklama-api",
        daemon=True
    )
    _sunucu_thread.start()

    bitis = time.monotonic() + bekleme_suresi
    while time.monotonic() < bitis:
        if port_dinleniyor_mu("127.0.0.1", 8000):
            logging.info("API sunucusu hazır.")
            return
        time.sleep(0.1)

    logging.warning(f"API sunucusu {bekleme_suresi:.0f} saniye içinde başlatılamadı; devam ediliyor.")


def yerel_ip_al() -> str:
    """Makinenin yerel ağ IPv4 adresini tespit eder."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def udp_kesif_yanitlayici_baslat(port: int = 8005) -> None:
    """Ana Bilgisayar (Sunucu) açıkken arka planda çalışarak ağdaki istemcilerin sunucuyu otomatik bulmasını sağlar."""
    def _dinle():
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("", port))
            logging.info(f"UDP Keşif Yanıtlayıcı başlatıldı (Port: {port}).")
            while True:
                data, addr = sock.recvfrom(1024)
                if data == b"OTO_YOKLAMA_KESIF":
                    ip = yerel_ip_al()
                    yanit = f"OTO_YOKLAMA_SUNUCU|http://{ip}:8000".encode("utf-8")
                    sock.sendto(yanit, addr)
        except Exception as e:
            logging.warning(f"UDP Keşif dinleyici sonlandı: {e}")

    t = threading.Thread(target=_dinle, daemon=True, name="oto-yoklama-udp-kesif")
    t.start()


def sunucu_dogrula(url: str, timeout: float = 1.5) -> bool:
    """Belirtilen URL'deki sunucunun aktif ve Süper Yöneticisinin kurulu olduğunu doğrular."""
    try:
        req = urllib.request.Request(
            f"{url.rstrip('/')}/auth/kurulum-durumu",
            headers={"User-Agent": "OtoYoklama-Client"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                veri = json.loads(resp.read().decode("utf-8"))
                return veri.get("kurulu") is True
    except Exception:
        return False
    return False


def kesif_adreslerini_al() -> list[str]:
    """UDP keşfi için genel ve yerel ağ broadcast adreslerini döndürür."""
    adresler = ["255.255.255.255"]
    ip = yerel_ip_al()
    parcali_ip = ip.split(".")
    if len(parcali_ip) == 4 and all(parca.isdigit() for parca in parcali_ip):
        if not ip.startswith("127."):
            adresler.append(".".join(parcali_ip[:3] + ["255"]))
    return adresler


def agdaki_sunucuyu_bul(timeout: float = 1.0, port: int = 8005) -> str | None:
    """Yerel ağda Süper Yöneticisi bulunan Ana Bilgisayarı otomatik bulur."""
    istek = b"OTO_YOKLAMA_KESIF"
    bitis = time.monotonic() + timeout
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(min(0.25, timeout))
        for adres in kesif_adreslerini_al():
            try:
                sock.sendto(istek, (adres, port))
            except OSError as e:
                logging.debug(f"UDP keşif paketi gönderilemedi ({adres}): {e}")

        while time.monotonic() < bitis:
            try:
                data, addr = sock.recvfrom(1024)
                text = data.decode("utf-8", errors="ignore")
                if text.startswith("OTO_YOKLAMA_SUNUCU|"):
                    sunucu_url = text.split("|", 1)[1].strip()
                    kalan = max(0.2, bitis - time.monotonic())
                    if sunucu_dogrula(sunucu_url, timeout=min(1.5, kalan)):
                        return sunucu_url
            except socket.timeout:
                continue
    except Exception as e:
        logging.warning(f"agdaki_sunucuyu_bul hatası: {e}")
    finally:
        sock.close()
    return None


def yerel_super_admin_var_mi() -> bool:
    """Yerel veritabanında aktif bir Süper Yönetici olup olmadığını kontrol eder."""
    try:
        from veritabani import db
        db.baglan_ve_hazirla()
        db.cursor.execute("SELECT COUNT(*) FROM kullanicilar WHERE super_admin_mi = 1 AND aktif = 1")
        row = db.cursor.fetchone()
        return bool(row and row[0] > 0)
    except Exception as e:
        logging.warning(f"yerel_super_admin_var_mi: {e}")
        return False


def hedef_sunucu_ve_mod_belirle() -> tuple[str, bool]:
    """Hangi sunucuya bağlanılacağını ve yerel API sunucusu açılıp açılmayacağını belirler.
    Dönüş: (hedef_url, yerel_sunucu_baslatilsin_mi)
    """
    from sistem_motoru import SistemMotoru
    baglanti_ayarlari = SistemMotoru.baglanti_ayarlarini_al()
    kayitli_mod = baglanti_ayarlari.get("mod", "otomatik")
    kayitli_sunucu = (baglanti_ayarlari.get("sunucu_adresi") or "").strip().rstrip("/")

    # 1. Eğer açıkça 'istemci' olarak ayarlanmış ve geçerli bir sunucu adresi varsa:
    if kayitli_mod == "istemci" and kayitli_sunucu:
        if sunucu_dogrula(kayitli_sunucu, timeout=2.0):
            logging.info(f"Kayıtlı kurum sunucusuna doğrudan bağlanılıyor: {kayitli_sunucu}")
            return kayitli_sunucu, False
        logging.warning(f"Kayıtlı sunucuya ulaşılamadı ({kayitli_sunucu}); ağ taranıyor...")

    # 2. Yerel veritabanında aktif bir Süper Yönetici var mı? (Ana Bilgisayar Kontrolü)
    if yerel_super_admin_var_mi():
        logging.info("Bu makinede Süper Yönetici mevcut. Ana Bilgisayar olarak yerel sunucu başlatılıyor.")
        return "http://127.0.0.1:8000", True

    # 3. Yerel süper yönetici yok (Yeni kurulum / İstemci bilgisayarı):
    # Ağdaki açık olan Ana Bilgisayarı UDP ile otomatik keşfet
    logging.info("Yerel süper yönetici yok. Yerel ağdaki Ana Bilgisayar aranıyor...")
    bulunan_sunucu = agdaki_sunucuyu_bul(timeout=1.0)
    if bulunan_sunucu:
        logging.info(f"Ağdaki Ana Bilgisayar otomatik keşfedildi: {bulunan_sunucu}")
        SistemMotoru.baglanti_ayarlarini_kaydet({"mod": "istemci", "sunucu_adresi": bulunan_sunucu})
        return bulunan_sunucu, False

    # 4. Ağda da bulunamadı: Yerel sunucuyu aç ve arayüzde bağlantı arama / ilk kurulum ekranını aç
    logging.info("Ağda ana bilgisayar bulunamadı. Yerel sunucu başlatılıyor.")
    return "http://127.0.0.1:8000?baglanti_ara=1", True


def guncelleme_motoru_baslat() -> None:
    """Versiyon dosyasini okuyarak guncelleme kontrolunu tetikler."""
    try:
        from guncelleyici import GuncellemeMotoru
        v_path = resource_path("versiyon.txt")
        logging.info(f"Versiyon dosyasi araniyor: {v_path}")
        if os.path.exists(v_path):
            with open(v_path, "r", encoding="utf-8") as vf:
                mevcut_versiyon = vf.read().strip()
            logging.info(f"Okunan mevcut versiyon: {mevcut_versiyon}")
            GuncellemeMotoru.kontrol_et(mevcut_versiyon)
        else:
            logging.error(f"versiyon.txt BULUNAMADI! Yol: {v_path}")
    except Exception as e:
        logging.error(f"Guncelleme motoru baslatilamadi: {e}")


def zaten_calisiyor_uyar() -> None:
    """Programın başka bir kopyası çalışıyorsa kullanıcıyı bilgilendirip çıkar."""
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    messagebox.showwarning(
        "Zaten Çalışıyor",
        "Elektronik Okul programı zaten arka planda veya başka bir pencerede çalışıyor.\n\n"
        "Lütfen açık olan pencereyi kullanın veya görev yöneticisinden kapatıp tekrar deneyin."
    )
    root.destroy()
    sys.exit(0)


# ─────────────────────────────────────────────
# 6. PENCERE OLUŞTURMA VE BAŞLATMA
# ─────────────────────────────────────────────
def arayuzu_baslat(hedef_url: str = "http://127.0.0.1:8000") -> None:
    """WebView penceresini oluşturur, olayları bağlar ve döngüyü başlatır."""
    kayitli = pencere_durumu_yukle()
    _son_durum["maximized"] = kayitli["maximized"]

    sep = "&" if "?" in hedef_url else "?"
    tam_url = f"{hedef_url}{sep}t={int(time.time())}"

    pencere = webview.create_window(
        title='Elektronik Okul Sistemi',
        url=tam_url,
        width=kayitli["width"],
        height=kayitli["height"],
        x=kayitli["x"],
        y=kayitli["y"],
        min_size=(1000, 650),
        resizable=True,
        maximized=kayitli["maximized"],
        background_color='#0F172A',
    )

    # Pencere olayları
    def _maximize_oldu():
        _son_durum["maximized"] = True

    def _restore_oldu():
        _son_durum["maximized"] = False

    def _kapaniyor():
        """Graceful shutdown: durumu kaydet, API sunucusunu durdur."""
        pencere_durumu_kaydet(pencere)
        if _sunucu is not None:
            logging.info("API sunucusu durduruluyor...")
            _sunucu.should_exit = True
        if _sunucu_thread is not None and _sunucu_thread.is_alive():
            _sunucu_thread.join(timeout=5)
            if _sunucu_thread.is_alive():
                logging.warning("API thread 5 saniyede durmadı; zorla bırakılıyor.")

    pencere.events.maximized += _maximize_oldu
    pencere.events.restored  += _restore_oldu
    pencere.events.closing   += _kapaniyor

    # Çalışma dizini kısayol, PyInstaller veya LAN istemcisinde değişebilir.
    # Cookie profili uygulama veri klasöründe sabit kalmalıdır.
    cache_klasoru = os.path.join(_yollar["ANA"], 'webview_cache_v4')
    os.makedirs(cache_klasoru, exist_ok=True)
    webview.start(private_mode=False, storage_path=cache_klasoru)


# ─────────────────────────────────────────────
# 7. GİRİŞ NOKTASI
# ─────────────────────────────────────────────
if __name__ == '__main__':
    multiprocessing.freeze_support()
    gecici_dosyalari_temizle()

    hedef_url, yerel_baslat = hedef_sunucu_ve_mod_belirle()

    if yerel_baslat:
        if port_dinleniyor_mu("127.0.0.1", 8000) and api_zaten_calisiyor_mu():
            zaten_calisiyor_uyar()
        else:
            api_sunucusunu_baslat()
        # Ana Bilgisayar olarak ağdaki istemcilerin keşif yapabilmesi için yanıtlayıcıyı başlat
        udp_kesif_yanitlayici_baslat()

    guncelleme_motoru_baslat()
    arayuzu_baslat(hedef_url)