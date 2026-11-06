import urllib.request
import urllib.parse
import webbrowser
import threading
import hashlib
import json
import os
import subprocess
import tempfile
import ssl
import shutil
import logging
import base64
import re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
from tkinter import messagebox
from sistem_motoru import SistemMotoru

GUNCELLEME_IMZA_ANAHTARI = "7OvpGXOt12/XlXY377sJhrcpA7E4RmlvfikuSG1kyUc="
MAKSIMUM_KURULUM_BOYUTU = 500 * 1024 * 1024

def surum_gecerli_mi(surum):
    return isinstance(surum, str) and bool(re.fullmatch(r"v?\d+(?:\.\d+)+", surum.strip(), re.IGNORECASE))

def manifest_imza_yukunu_olustur(manifest):
    return json.dumps(
        {alan: manifest[alan] for alan in ("version", "installer_url", "sha256")},
        ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")

def manifest_imzasini_dogrula(manifest):
    imza = manifest.get("signature")
    if not isinstance(imza, str) or not imza:
        raise ValueError("Güncelleme manifesti dijital imza içermiyor.")
    try:
        anahtar = Ed25519PublicKey.from_public_bytes(
            base64.b64decode(GUNCELLEME_IMZA_ANAHTARI, validate=True)
        )
        anahtar.verify(base64.b64decode(imza, validate=True), manifest_imza_yukunu_olustur(manifest))
    except (ValueError, InvalidSignature) as exc:
        raise ValueError("Güncelleme manifesti dijital imza doğrulamasından geçemedi.") from exc


def surum_parse(surum):
    """v1.9, v1.10, v2.3.1.1 gibi surumleri dogru sirada karsilastirir.
    packaging.version yerine tuple karsilastirmasi kullanilir;
    boylece 4+ parcali versiyonlar da sorunsuz calisir.
    """
    temiz = str(surum).strip().lower().removeprefix("v")
    try:
        return tuple(int(x) for x in temiz.split("."))
    except ValueError:
        return (0,)

def sha256_hesapla(dosya_yolu):
    ozet = hashlib.sha256()
    with open(dosya_yolu, "rb") as dosya:
        for parca in iter(lambda: dosya.read(1024 * 1024), b""):
            ozet.update(parca)
    return ozet.hexdigest().lower()


def guncelleme_paketi_indir(manifest_url, hedef_klasor=None):
    """Manifestteki installer'ı SSL güvenli akışla indirir ve SHA-256 eşleşmesini doğrular."""
    ctx = ssl.create_default_context()
    manifest_parsed = urllib.parse.urlparse(manifest_url)
    if manifest_parsed.scheme != "https" or manifest_parsed.hostname not in ("raw.githubusercontent.com",):
        raise ValueError("Güncelleme manifesti yalnızca güvenilir GitHub kaynağından alınabilir.")

    req_manifest = urllib.request.Request(manifest_url, headers={'User-Agent': 'Mozilla/5.0', 'Cache-Control': 'no-cache'})
    with urllib.request.urlopen(req_manifest, timeout=10, context=ctx) as cevap:
        manifest = json.loads(cevap.read().decode("utf-8"))
    manifest_imzasini_dogrula(manifest)
        
    url = manifest["installer_url"]
    installer_parsed = urllib.parse.urlparse(url)
    if installer_parsed.scheme != "https" or installer_parsed.hostname not in ("github.com", "objects.githubusercontent.com"):
        raise ValueError("Güncelleme paketi güvenilir GitHub kaynağında değil.")
    beklenen_hash = manifest["sha256"].lower()
    if not surum_gecerli_mi(manifest.get("version")):
        raise ValueError("Güncelleme sürümü geçersiz.")
    klasor = hedef_klasor or tempfile.gettempdir()
    v_name = manifest["version"].replace(".", "_")
    hedef = os.path.join(klasor, f"Elektronik_Okul_{v_name}_guncelleme.exe")

    # SSL sertifika hatası yaşamamak için context=ctx ile akışlı indirme yapıyoruz
    req_file = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req_file, timeout=60, context=ctx) as response, open(hedef, 'wb') as out_file:
        toplam = 0
        while True:
            parca = response.read(1024 * 1024)
            if not parca:
                break
            toplam += len(parca)
            if toplam > MAKSIMUM_KURULUM_BOYUTU:
                raise ValueError("Güncelleme paketi izin verilen boyutu aşıyor.")
            out_file.write(parca)

    if sha256_hesapla(hedef) != beklenen_hash:
        if os.path.exists(hedef):
            os.remove(hedef)
        raise ValueError("Güncelleme paketi SHA-256 doğrulamasından geçemedi.")
    return hedef, manifest["version"]

class GuncellemeMotoru:
    @staticmethod
    def kontrol_et(mevcut_versiyon):
        versiyon_url = "https://raw.githubusercontent.com/ada-netizen/Oto-Yoklama-2/refs/heads/main/versiyon.txt"
        manifest_url = "https://raw.githubusercontent.com/ada-netizen/Oto-Yoklama-2/refs/heads/main/update_manifest.json"
        indirme_linki = "https://github.com/ada-netizen/Oto-Yoklama-2/releases/latest"

        def islem():
            try:
                ctx = ssl.create_default_context()

                # İnternete bağlanıp en güncel sürüm numarasını çeker
                req = urllib.request.Request(manifest_url, headers={'User-Agent': 'Mozilla/5.0', 'Cache-Control': 'no-cache'})
                manifest = None
                try:
                    with urllib.request.urlopen(req, timeout=5, context=ctx) as response:
                        manifest = json.loads(response.read().decode('utf-8'))
                except Exception as e:
                    logging.warning(f"Manifest okunamadi, versiyon.txt deneniyor: {e}")
                    with urllib.request.urlopen(versiyon_url, timeout=5, context=ctx) as response:
                        manifest = {"version": response.read().decode('utf-8').strip()}
                        
                if not manifest or "version" not in manifest:
                    return

                if manifest.get("signature"):
                    manifest_imzasini_dogrula(manifest)
                en_yeni_versiyon = manifest["version"]

                if surum_parse(en_yeni_versiyon) > surum_parse(mevcut_versiyon):
                    import time
                    time.sleep(1) # Kısa bir bekleme
                    import tkinter as tk
                    from tkinter import messagebox
                    root = tk.Tk()
                    root.withdraw() # Gizli pencere
                    
                    cevap = messagebox.askyesno(
                        "Yeni Güncelleme Çıktı!",
                        f"Programın yeni bir sürümü bulundu!\n\n"
                        f"Sizin Sürümünüz: {mevcut_versiyon}\n"
                        f"Yeni Sürüm: {en_yeni_versiyon}\n\n"
                        f"Yeni sürümü (Tek tıklamalı güncel .exe dosyasını) indirmek ister misiniz?",
                        parent=root
                    )
                    if cevap:
                        yollar = SistemMotoru.klasorleri_ve_yollari_hazirla()
                        basarili, hata = SistemMotoru.yedek_al(yollar["DB"], {}, yollar["YEDEK"])
                        if not basarili:
                            messagebox.showerror("Güncelleme iptal edildi", f"Veri yedeği alınamadı: {hata}", parent=root)
                        else:
                            indirildi = False
                            if all(manifest.get(alan) for alan in ("installer_url", "sha256", "signature")):
                                try:
                                    paket, _ = guncelleme_paketi_indir(manifest_url)
                                    subprocess.Popen([paket])
                                    os._exit(0) # Programi hemen kapat, boylece installer dosyalari uzerine yazabilsin
                                except Exception as err:
                                    logging.error(f"Otomatik paket indirme hatasi: {err}")

                            # Otomatik doğrudan indirme başarısız olduysa veya manifest yoksa tarayıcıyı aç
                            try:
                                target_url = manifest.get("installer_url") or indirme_linki
                                messagebox.showinfo(
                                    "İndirme Başlatılıyor",
                                    "Güncelleme kurulum sayfası tarayıcınızda açılıyor.\n\n"
                                    "Açılan sayfadan yeni kurulum dosyasını indirip kurabilirsiniz.",
                                    parent=root
                                )
                                try:
                                    os.startfile(target_url)
                                except Exception:
                                    webbrowser.open(target_url)
                            except Exception as e_tarayici:
                                logging.error(f"Tarayici acilamadi: {e_tarayici}")
                                
                    root.destroy()
            except Exception as e:
                logging.error(f"Guncelleme kontrol hatasi: {e}")

        # Program açılışını yavaşlatmamak için arka planda başlatıyoruz
        threading.Thread(target=islem, daemon=True).start()
