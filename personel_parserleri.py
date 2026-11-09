"""Personel kaynak formatlarini standart parser ciktilarina yonlendirir."""

from excel_motoru import ExcelMotoru


class PersonelParserHatasi(ValueError):
    """Personel kaynagi taninamadiginda veya bos oldugunda kullanilir."""


def mebbis_personel_listesi_oku(temp_yol, yukleme_tipi=None):
    """MEBBIS formatini tespit eder ve standart personel listesi dondurur."""
    if yukleme_tipi == "mebbis_gorevlendirme" or ExcelMotoru.mebbis_gorevlendirme_mi(temp_yol):
        personeller = ExcelMotoru.mebbis_gorevlendirme_personel_oku(temp_yol)
        kaynak = "MEBBIS Gorevlendirme"
        bos_mesaj = "MEBBİS Görevlendirme personel tablosu boş veya okunamadı."
    elif yukleme_tipi == "mebbis_kadrolu" or ExcelMotoru.mebbis_mi_kontrol_et(temp_yol):
        personeller = ExcelMotoru.mebbis_personel_oku(temp_yol)
        kaynak = "MEBBIS Kadrolu"
        bos_mesaj = "MEBBİS personel listesi boş veya okunamadı."
    else:
        return None

    if not personeller:
        raise PersonelParserHatasi(bos_mesaj)

    return personeller, kaynak
