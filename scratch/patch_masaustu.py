with open("masaustu.py", "r", encoding="utf-8") as f:
    content = f.read()

target = '''def api_sunucusunu_baslat(bekleme_suresi: float = 10.0) -> None:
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

    logging.warning(f"API sunucusu {bekleme_suresi:.0f} saniye içinde başlatılamadı; devam ediliyor.")'''

new_block = '''def api_sunucusunu_baslat(bekleme_suresi: float = 10.0) -> None:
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


def agdaki_sunucuyu_bul(timeout: float = 1.0, port: int = 8005) -> str | None:
    """Yerel ağa UDP broadcast göndererek açık olan Ana Bilgisayarı otomatik bulur."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(timeout)
        sock.sendto(b"OTO_YOKLAMA_KESIF", ("<broadcast>", port))

        bitis = time.monotonic() + timeout
        while time.monotonic() < bitis:
            try:
                data, addr = sock.recvfrom(1024)
                text = data.decode("utf-8", errors="ignore")
                if text.startswith("OTO_YOKLAMA_SUNUCU|"):
                    sunucu_url = text.split("|", 1)[1].strip()
                    if sunucu_dogrula(sunucu_url, timeout=1.5):
                        sock.close()
                        return sunucu_url
            except socket.timeout:
                break
        sock.close()
    except Exception as e:
        logging.warning(f"agdaki_sunucuyu_bul hatası: {e}")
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
    return "http://127.0.0.1:8000?baglanti_ara=1", True'''

assert target in content, "Target not found in masaustu.py"
content = content.replace(target, new_block, 1)

# Now update arayuzu_baslat and __main__
old_arayuz = '''def arayuzu_baslat() -> None:
    """WebView penceresini oluşturur, olayları bağlar ve döngüyü başlatır."""
    kayitli = pencere_durumu_yukle()
    _son_durum["maximized"] = kayitli["maximized"]

    pencere = webview.create_window(
        title='Elektronik Okul Sistemi',
        url=f'http://127.0.0.1:8000/?t={int(time.time())}',
        width=kayitli["width"],
        height=kayitli["height"],
        x=kayitli["x"],
        y=kayitli["y"],
        min_size=(1000, 650),
        resizable=True,
        maximized=kayitli["maximized"],
        background_color='#0F172A',
    )'''

new_arayuz = '''def arayuzu_baslat(hedef_url: str = "http://127.0.0.1:8000") -> None:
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
    )'''

assert old_arayuz in content, "old_arayuz not found in masaustu.py"
content = content.replace(old_arayuz, new_arayuz, 1)

old_main = '''if __name__ == '__main__':
    multiprocessing.freeze_support()
    gecici_dosyalari_temizle()

    if port_dinleniyor_mu("127.0.0.1", 8000) and api_zaten_calisiyor_mu():
        zaten_calisiyor_uyar()
    else:
        api_sunucusunu_baslat()

    guncelleme_motoru_baslat()
    arayuzu_baslat()'''

new_main = '''if __name__ == '__main__':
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
    arayuzu_baslat(hedef_url)'''

assert old_main in content, "old_main not found in masaustu.py"
content = content.replace(old_main, new_main, 1)

with open("masaustu.py", "w", encoding="utf-8", newline="\r\n") as f:
    f.write(content)

print("masaustu.py patched successfully")

