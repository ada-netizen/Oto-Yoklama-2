with open("routes/sistem.py", "r", encoding="utf-8") as f:
    content = f.read()

target = '''@router.get("/ayarlar-getir")
def ayarlar_getir():
    return {"ayarlar": ayarlari_al(), "yollar": yollar}'''

new_block = '''class BaglantiAyarlariModel(BaseModel):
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
    return {"ayarlar": ayarlari_al(), "yollar": yollar}'''

assert target in content, "Target not found in routes/sistem.py"
content = content.replace(target, new_block, 1)

with open("routes/sistem.py", "w", encoding="utf-8", newline="\r\n") as f:
    f.write(content)

print("routes/sistem.py patched successfully")

