with open("sistem_motoru.py", "r", encoding="utf-8") as f:
    content = f.read()

old_yollar = '''            "AYARLAR": os.path.join(ana_klasor, "yoklama_ayarlar.json"),
            "LOG": os.path.join(ana_klasor, "sistem_hatalari.log")'''

new_yollar = '''            "AYARLAR": os.path.join(ana_klasor, "yoklama_ayarlar.json"),
            "BAGLANTI_AYARLARI": os.path.join(ana_klasor, "baglanti_ayarlari.json"),
            "LOG": os.path.join(ana_klasor, "sistem_hatalari.log")'''

assert old_yollar in content, "old_yollar not found"
content = content.replace(old_yollar, new_yollar, 1)

old_ayarlar = '''    @staticmethod
    def ayarlari_kaydet(ayar_dosyasi, ayarlar):
        """Ayarları JSON dosyasına yazar."""
        try:
            with open(ayar_dosyasi, 'w', encoding='utf-8') as f: json.dump(ayarlar, f, ensure_ascii=False, indent=4)
        except Exception as e:
            logging.error(f"ayarlari_kaydet hatasi: {e}")'''

new_methods = '''    @staticmethod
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
            return False'''

assert old_ayarlar in content, "old_ayarlar not found"
content = content.replace(old_ayarlar, new_methods, 1)

with open("sistem_motoru.py", "w", encoding="utf-8", newline="\r\n") as f:
    f.write(content)

print("sistem_motoru.py patched successfully")

