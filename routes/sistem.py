from fastapi import APIRouter, File, UploadFile, BackgroundTasks, Form, Body, HTTPException, Request, Depends
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel
from typing import List, Optional
import os, json, re, tempfile, shutil, uuid, ipaddress, socket
from pathlib import Path
from urllib.parse import urlsplit
import pandas as pd
from datetime import datetime, timedelta
from veritabani import VeritabaniYoneticisi
from sistem_motoru import SistemMotoru
from excel_motoru import ExcelMotoru
from pdf_motoru import PDFYoneticisi
import logging
from araclar import VeriAraclari
from dependencies import db, yollar, ayarlar, islem_logla, islem_loglari, create_job, update_job, get_job, GLOBAL_ISLEMLER, islem_durumlari, get_aktif_kullanici, yetki_gerekli
from utils import *

router = APIRouter()
MAKS_LOGO_BOYUTU = 5 * 1024 * 1024

def _logo_icerigi_gecerli_mi(uzanti: str, icerik: bytes) -> bool:
    imzalar = {
        ".png": b"\x89PNG\r\n\x1a\n",
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
        ".ico": b"\x00\x00\x01\x00",
    }
    if uzanti in imzalar:
        return icerik.startswith(imzalar[uzanti])
    if uzanti == ".svg":
        try:
            metin = icerik.decode("utf-8-sig", errors="strict").lstrip()
            return "<svg" in metin[:1024].lower()
        except UnicodeDecodeError:
            return False
    return False

@router.get("/versiyon")
def versiyon_getir():
    import sys, os, logging
    from pathlib import Path
    try:
        base_path = Path(sys._MEIPASS)
    except Exception:
        base_path = Path(__file__).resolve().parent.parent
    try:
        v_path = base_path / "versiyon.txt"
        with open(v_path, "r", encoding="utf-8") as f:
            v = f.read().strip()
            if not v: raise ValueError("versiyon.txt bos")
            return {"versiyon": v}
    except Exception as e:
        logging.error(f"versiyon.txt okunamadi. Hata: {e}")
        return {"versiyon": "v2.0"}

@router.get("/islem-durumu/{job_id}")
def islem_durumu(job_id: str):
    return get_job(job_id)


@router.get("/dosya/indir")
def dosya_indir(
    yol: str, 
    indir: Optional[bool] = False, 
    dosya_adi: Optional[str] = None, 
    aktif_kullanici = Depends(get_aktif_kullanici)
):
    """
    Sistem tarafından üretilen PDF, Excel veya Word belgelerini istemciye sunar veya indirir.
    Güvenlik: Yalnızca izin verilen veri ve çıktı dizinlerindeki dosyalara erişilebilir.
    """
    if not yol:
        raise HTTPException(status_code=400, detail="Dosya yolu belirtilmedi.")

    gercek_yol = os.path.normpath(os.path.abspath(yol))

    izin_verilen_dizinler = [
        Path(yollar["PDF"]).resolve(),
        Path(yollar["ANA"]).resolve() / "PDF_Ciktilari",
    ]
    dosya_yolu = Path(gercek_yol).resolve()
    guvenli = any(
        dosya_yolu == dizin or dizin in dosya_yolu.parents
        for dizin in izin_verilen_dizinler
    )
    if not guvenli or not os.path.isfile(gercek_yol):
        raise HTTPException(status_code=404, detail="Belirtilen dosya bulunamadı veya erişim yetkiniz yok.")

    uzanti = os.path.splitext(gercek_yol)[1].lower()
    ad = dosya_adi or os.path.basename(gercek_yol)

    media_type = "application/octet-stream"
    if uzanti == ".pdf":
        media_type = "application/pdf"
    elif uzanti in (".xlsx", ".xls"):
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif uzanti in (".docx", ".doc"):
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    disposition = "attachment" if (indir or uzanti != ".pdf") else "inline"

    return FileResponse(
        gercek_yol,
        media_type=media_type,
        filename=ad,
        content_disposition_type=disposition
    )

@router.get("/loglar")
def loglari_getir(aktif_kullanici=Depends(yetki_gerekli("admin"))):
    try:
        with open(yollar["LOG"], "r", encoding="utf-8") as dosya:
            kayitlar = [json.loads(satir) for satir in dosya if satir.strip()]
        return {"loglar": list(reversed(kayitlar[-200:]))}
    except (OSError, json.JSONDecodeError):
        return {"loglar": list(reversed(islem_loglari))}


@router.delete("/loglar")
def loglari_temizle(aktif_kullanici=Depends(yetki_gerekli("admin"))):
    islem_loglari.clear()
    try:
        open(yollar["LOG"], "w", encoding="utf-8").close()
    except OSError as e:
        return {"basarili": False, "mesaj": f"Loglar temizlenemedi: {e}"}
    return {"basarili": True, "mesaj": "İşlem logları temizlendi."}


class BaglantiAyarlariModel(BaseModel):
    mod: Optional[str] = "otomatik"
    sunucu_adresi: Optional[str] = ""

class BaglantiTestModel(BaseModel):
    sunucu_adresi: str

@router.get("/baglanti-ayarlari")
def baglanti_ayarlari_getir():
    from dependencies import yerel_ip_al
    ayarlar = SistemMotoru.baglanti_ayarlarini_al(yollar.get("BAGLANTI_AYARLARI"))
    ip = yerel_ip_al()
    return {
        "basarili": True,
        "ayarlar": ayarlar,
        "yerel_ip": ip,
        "varsayilan_sunucu": f"http://{ip}:8000"
    }

@router.post("/baglanti-ayarlari")
def baglanti_ayarlari_kaydet(veri: BaglantiAyarlariModel):
    mevcut = SistemMotoru.baglanti_ayarlarini_al(yollar.get("BAGLANTI_AYARLARI"))
    mevcut["mod"] = veri.mod or "otomatik"
    mevcut["sunucu_adresi"] = (veri.sunucu_adresi or "").strip().rstrip("/")
    basarili = SistemMotoru.baglanti_ayarlarini_kaydet(mevcut, yollar.get("BAGLANTI_AYARLARI"))
    return {
        "basarili": basarili,
        "mesaj": "Bağlantı ayarları kaydedildi." if basarili else "Kayıt başarısız.",
        "ayarlar": mevcut
    }

@router.post("/baglanti-test-et")
def baglanti_test_et(veri: BaglantiTestModel):
    import urllib.request
    adres = (veri.sunucu_adresi or "").strip().rstrip("/")
    if not adres:
        return {"basarili": False, "mesaj": "Lütfen bir sunucu adresi veya IP giriniz."}
    if not (adres.startswith("http://") or adres.startswith("https://")):
        adres = f"http://{adres}"
    if ":" not in adres.replace("http://", "").replace("https://", ""):
        adres = f"{adres}:8000"
    parcalar = urlsplit(adres)
    if parcalar.scheme not in ("http", "https") or not parcalar.hostname:
        return {"basarili": False, "tam_adres": adres, "mesaj": "Geçersiz sunucu adresi."}
    try:
        adresler = {
            ipaddress.ip_address(kayit[4][0])
            for kayit in socket.getaddrinfo(parcalar.hostname, parcalar.port or 80, type=socket.SOCK_STREAM)
        }
        if not adresler or any(
            ip.is_loopback or ip.is_link_local or ip.is_unspecified or not ip.is_private
            for ip in adresler
        ):
            return {"basarili": False, "tam_adres": adres, "mesaj": "Yalnızca özel yerel ağ adresleri test edilebilir."}
    except (ValueError, socket.gaierror):
        return {"basarili": False, "tam_adres": adres, "mesaj": "Sunucu adresi çözümlenemedi."}
        
    test_url = f"{adres}/auth/kurulum-durumu"
    try:
        req = urllib.request.Request(test_url, headers={"User-Agent": "OtoYoklama-Test"})
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                return {
                    "basarili": True,
                    "tam_adres": adres,
                    "kurulu": data.get("kurulu", False),
                    "mesaj": "Ana bilgisayara bağlantı başarılı!"
                }
    except Exception as e:
        return {
            "basarili": False,
            "tam_adres": adres,
            "mesaj": f"Ana bilgisayara bağlanılamadı ({str(e)}). Lütfen IP adresini ve ana makinenin açık olduğunu kontrol edin."
        }
    return {"basarili": False, "tam_adres": adres, "mesaj": "Bağlantı kurulamadı."}

@router.get("/ayarlar-getir")
def ayarlar_getir():
    return {"ayarlar": ayarlari_al(), "yollar": yollar}


@router.post("/ayarlar-kaydet")
async def ayarlar_kaydet(request: Request, aktif_kullanici=Depends(yetki_gerekli("admin"))):
    try:
        yeni = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Geçersiz JSON verisi.")
    if not isinstance(yeni, dict):
        raise HTTPException(status_code=400, detail="Ayar verisi sözlük formatında olmalıdır.")
    ayar = ayarlari_al()
    ayar.update(yeni)
    SistemMotoru.ayarlari_kaydet(yollar["AYARLAR"], ayar)
    return {"basarili": True, "mesaj": "Ayarlar başarıyla kaydedildi."}


@router.post("/logo-yukle")
async def logo_yukle(tur: str = Form(...), dosya: UploadFile = File(...), aktif_kullanici=Depends(yetki_gerekli("admin"))):
    """tur: 'meb' veya 'okul'"""
    if tur not in ("meb", "okul"):
        raise HTTPException(status_code=400, detail="Geçersiz logo türü.")
    uzanti = Path(dosya.filename or "").suffix.lower()
    if uzanti not in (".png", ".jpg", ".jpeg", ".ico", ".svg"):
        raise HTTPException(status_code=400, detail="Yalnızca PNG, JPG, JPEG, ICO veya SVG yüklenebilir.")
    icerik = await dosya.read(MAKS_LOGO_BOYUTU + 1)
    if len(icerik) > MAKS_LOGO_BOYUTU:
        raise HTTPException(status_code=413, detail="Logo dosyası 5 MB'dan büyük olamaz.")
    if not _logo_icerigi_gecerli_mi(uzanti, icerik):
        raise HTTPException(status_code=400, detail="Logo dosyasının içerik türü doğrulanamadı.")
    hedef_klasor = yollar["MEB_LOGO"] if tur == "meb" else yollar["OKUL_LOGO"]
    if not os.path.exists(hedef_klasor):
        os.makedirs(hedef_klasor)
    hedef_yol = os.path.join(hedef_klasor, f"{uuid.uuid4().hex}{uzanti}")
    with open(hedef_yol, "wb") as buffer:
        buffer.write(icerik)

    ayar = ayarlari_al()
    anahtar = "meb_logosu" if tur == "meb" else "okul_logosu"
    ayar[anahtar] = hedef_yol
    SistemMotoru.ayarlari_kaydet(yollar["AYARLAR"], ayar)
    return {"basarili": True, "mesaj": "Logo başarıyla yüklendi.", "yol": hedef_yol}


@router.post("/yedek-al")
def yedek_al(aktif_kullanici=Depends(yetki_gerekli("admin"))):
    ayar = ayarlari_al()
    basarili, hata = SistemMotoru.yedek_al(yollar["DB"], ayar, yollar["YEDEK"])
    if basarili:
        ayar["son_yedekleme_gunu"] = datetime.now().strftime("%Y-%m-%d")
        SistemMotoru.ayarlari_kaydet(yollar["AYARLAR"], ayar)
        islem_logla("bilgi", "Yedekleme", "Veritabanı yedeği oluşturuldu.")
        return {"basarili": True, "mesaj": "Veritabanı başarıyla yedeklendi!"}
    islem_logla("hata", "Yedekleme", f"Yedekleme başarısız: {hata}")
    return {"basarili": False, "mesaj": f"Yedekleme Hatası: {hata}"}


@router.get("/yedekler-listele")
def yedekler_listele(aktif_kullanici=Depends(yetki_gerekli("admin"))):
    ayar = ayarlari_al()
    return {"yedekler": SistemMotoru.yedekleri_listele(ayar, yollar["YEDEK"])}


@router.post("/yedek-geri-yukle")
async def yedek_geri_yukle(request: Request, aktif_kullanici=Depends(yetki_gerekli("admin"))):
    veri = await request.json()
    ayar = ayarlari_al()
    hedef_klasor = ayar.get("yedek_kayit_klasoru", yollar["YEDEK"])
    dosya_adi = veri.get("dosya", "")
    if os.path.basename(dosya_adi) != dosya_adi or not dosya_adi.startswith("veritabani_yedek_") or not dosya_adi.endswith(".db"):
        return {"basarili": False, "mesaj": "Geçersiz yedek dosyası."}
    kaynak_yol = os.path.join(hedef_klasor, dosya_adi)
    if not os.path.exists(kaynak_yol):
        return {"basarili": False, "mesaj": "Seçilen yedek dosyası bulunamadı."}
    try:
        mevcut_yedek_basarili, mevcut_yedek_hatasi = SistemMotoru.yedek_al(db.db_yolu, ayar, yollar["YEDEK"])
        if not mevcut_yedek_basarili:
            return {"basarili": False, "mesaj": f"Mevcut veriler korunamadı: {mevcut_yedek_hatasi}"}
        db.kapat()
        shutil.copy(kaynak_yol, yollar["DB"])
        
        # Ayarları da geri yükle
        zaman_etiketi = dosya_adi.replace("veritabani_yedek_", "").replace(".db", "")
        ayarlar_kaynak = os.path.join(hedef_klasor, f"ayarlar_yedek_{zaman_etiketi}.json")
        if os.path.exists(ayarlar_kaynak):
            shutil.copy(ayarlar_kaynak, yollar["AYARLAR"])
            # Geri yüklenen ayarları sistemin hemen kullanması için güncelliyoruz
            global ayarlar
            ayarlar = SistemMotoru.ayarlari_yukle(yollar["AYARLAR"])
            
        db.baglan_ve_hazirla()
        islem_logla("uyarı", "Geri yükleme", f"Yedek geri yüklendi: {dosya_adi}")
        return {"basarili": True, "mesaj": "Yedek başarıyla yüklendi. Sayfayı yenileyin."}
    except Exception as e:
        db.baglan_ve_hazirla()
        islem_logla("hata", "Geri yükleme", f"Yedek yüklenemedi: {e}")
        return {"basarili": False, "mesaj": f"Yedek yüklenirken hata oluştu: {e}"}


@router.post("/son-islemi-geri-al")
def son_islemi_geri_al():
    yedekler = SistemMotoru.yedekleri_listele(ayarlari_al(), yollar["YEDEK"])
    if not yedekler:
        return {"basarili": False, "mesaj": "Geri alınabilecek bir yedek bulunamadı."}
    sonuc = yedek_geri_yukle({"dosya": yedekler[0]["dosya_adi"]})
    if sonuc["basarili"]:
        islem_logla("uyarı", "Geri alma", "Son işlem geri alındı.")
    return sonuc



@router.delete("/veritabani-sifirla")
def veritabani_sifirla(aktif_kullanici=Depends(yetki_gerekli("admin"))):
    basarili, hata = SistemMotoru.yedek_al(db.db_yolu, ayarlari_al(), yollar["YEDEK"])
    if not basarili:
        return {"basarili": False, "mesaj": f"Sıfırlama öncesi yedek alınamadı: {hata}"}
    db.sifirla()
    islem_logla("uyarı", "Veritabanı sıfırlama", "Tüm veritabanı sıfırlandı.")
    return {"basarili": True, "mesaj": "Tüm veritabanı başarıyla sıfırlandı."}


class GeriBildirim(BaseModel):
    isim: Optional[str] = ""
    eposta: Optional[str] = ""
    tur: str
    mesaj: str

# Kendi e-postanıza mesaj gelmesi için formspree.io veya web3forms.com üzerinden aldığınız API URL'sini buraya yapıştırın.
# Örnek Formspree: "https://formspree.io/f/xbjnq..."
# Örnek Web3Forms: "https://api.web3forms.com/submit" (Ayrıca subject veya access_key göndermek gerekir)
GERI_BILDIRIM_URL = "https://formspree.io/f/mqpapdkd" 

@router.post("/geri-bildirim")
def geri_bildirim_gonder(veri: GeriBildirim):
    if not GERI_BILDIRIM_URL:
        # Eğer henüz URL girilmediyse, mesajı log dosyasına yazıp başarıyla iletilmiş gibi yapalım (Prototip testi için)
        import logging
        logging.info(f"YENİ GERİ BİLDİRİM ({veri.tur}):\nKimden: {veri.isim} ({veri.eposta})\nMesaj: {veri.mesaj}")
        return {"basarili": True, "mesaj": "Sistem test modunda olduğu için mesajınız başarıyla yerel kayıtlara alındı."}
    
    # Gerçek gönderim
    import urllib.request
    import json
    
    payload = {
        "İsim_Kurum": veri.isim,
        "Eposta": veri.eposta,
        "Mesaj_Türü": veri.tur,
        "Mesaj": veri.mesaj
    }
    
    try:
        import ssl
        import logging
        ctx = ssl.create_default_context()
        
        req = urllib.request.Request(
            GERI_BILDIRIM_URL,
            data=json.dumps(payload).encode('utf-8'),
            headers={'Content-Type': 'application/json', 'Accept': 'application/json', 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36'}
        )
        with urllib.request.urlopen(req, timeout=10, context=ctx) as response:
            logging.info("Geri bildirim basariyla gonderildi.")
            return {"basarili": True, "mesaj": "Mesajınız başarıyla iletildi."}
    except Exception as e:
        import logging
        logging.error(f"Geri bildirim gonderim hatasi: {str(e)}")
        return {"basarili": False, "mesaj": f"Mesaj gönderilirken hata oluştu (Lütfen app.log dosyasını kontrol edin)"}

@router.post("/arsivle")
async def arsivle_sistem(request: Request, aktif_kullanici=Depends(yetki_gerekli("admin"))):
    data = await request.json()
    arsiv_adi = data.get("arsiv_adi", "Arsiv")
    
    import shutil, os
    from dependencies import db, yollar
    
    arsiv_klasoru = os.path.join(yollar["ANA"], "Arsivler", arsiv_adi)
    os.makedirs(arsiv_klasoru, exist_ok=True)
    
    try:
        # Copy DB
        if os.path.exists(yollar["DB"]):
            shutil.copy(yollar["DB"], os.path.join(arsiv_klasoru, "yoklama_veritabani.db"))
        
        # Copy PDFs
        if os.path.exists(yollar["PDF"]):
            hedef_pdf = os.path.join(arsiv_klasoru, "PDF_Ciktilari")
            if os.path.exists(hedef_pdf):
                shutil.rmtree(hedef_pdf)
            shutil.copytree(yollar["PDF"], hedef_pdf)
            
        # Sifirla DB (Keep personel)
        db.sifirla()
        
        return {"basarili": True, "mesaj": "Arşivleme tamamlandı ve veritabanı sıfırlandı."}
    except Exception as e:
        return {"basarili": False, "mesaj": f"Hata: {str(e)}"}


@router.get("/sistem-teshis")
def sistem_teshis_getir(aktif_kullanici=Depends(yetki_gerekli("admin"))):
    """Sistem sağlığı, SQLite bütünlük ve kayıt teşhis verilerini döndürür."""
    import platform
    try:
        db_yolu = db.db_yolu
        db_boyut_kb = round(os.path.getsize(db_yolu) / 1024, 1) if os.path.exists(db_yolu) else 0

        # SQLite PRAGMA kontrolleri
        integrity = "OK"
        journal_mode = "WAL"
        try:
            db.cursor.execute("PRAGMA integrity_check")
            row = db.cursor.fetchone()
            if row:
                integrity = str(row[0])
            db.cursor.execute("PRAGMA journal_mode")
            row_j = db.cursor.fetchone()
            if row_j:
                journal_mode = str(row_j[0]).upper()
        except Exception as pe:
            logging.warning(f"Pragma kontrol uyarısı: {pe}")

        # Kayıt sayıları
        ogrenci_sayisi = 0
        devamsizlik_sayisi = 0
        personel_sayisi = 0
        evrak_sayisi = 0
        try:
            db.cursor.execute("SELECT COUNT(*) FROM ogrenciler")
            ogrenci_sayisi = db.cursor.fetchone()[0]
            db.cursor.execute("SELECT COUNT(*) FROM devamsizliklar")
            devamsizlik_sayisi = db.cursor.fetchone()[0]
            db.cursor.execute("SELECT COUNT(*) FROM personel")
            personel_sayisi = db.cursor.fetchone()[0]
            db.cursor.execute("SELECT COUNT(*) FROM uretilen_evraklar")
            evrak_sayisi = db.cursor.fetchone()[0]
        except Exception as ce:
            logging.warning(f"Kayıt sayısı sorgu uyarısı: {ce}")

        durum_kayitlari = {}
        try:
            db.cursor.execute(
                "SELECT anahtar, deger, guncellenme_tarihi FROM sistem_durum_kayitlari"
            )
            durum_kayitlari = {
                anahtar: {"deger": deger, "tarih": tarih}
                for anahtar, deger, tarih in db.cursor.fetchall()
            }
        except Exception as de:
            logging.warning(f"Sistem durum kayıtları okunamadı: {de}")

        return {
            "basarili": True,
            "veritabani": {
                "yol": db_yolu,
                "boyut_kb": db_boyut_kb,
                "butunluk": integrity,
                "journal_mode": journal_mode,
                "ogrenci_sayisi": ogrenci_sayisi,
                "devamsizlik_sayisi": devamsizlik_sayisi,
                "personel_sayisi": personel_sayisi,
                "evrak_sayisi": evrak_sayisi,
                "snapshot_var": getattr(db, "_son_snapshot", None) is not None,
                "migration_surumu": db.cursor.execute("PRAGMA user_version").fetchone()[0],
                "durum_kayitlari": durum_kayitlari,
                "litestream_replica": os.environ.get("YOKLAMA_REPLICA_PATH", "")
            },
            "sistem": {
                "python_versiyon": platform.python_version(),
                "os": f"{platform.system()} {platform.release()}",
                "versiyon": "v2.0 MEB Uyumlu",
                "zaman": datetime.now().strftime("%d.%m.%Y %H:%M:%S")
            }
        }
    except Exception as e:
        logging.error(f"/sistem-teshis genel hatası: {e}")
        return {"basarili": False, "mesaj": f"Sistem teşhis hatası: {e}"}
