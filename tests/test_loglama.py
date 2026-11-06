import logging

from loglama import JsonLogFormatter, hassas_veriyi_maskele


def test_log_hassas_verileri_maskeler():
    mesaj = "Authorization: Bearer gizli-token tc=12345678901"
    maskeli = hassas_veriyi_maskele(mesaj)
    assert "gizli-token" not in maskeli
    assert "12345678901" not in maskeli


def test_json_formatter_maskeli_mesaj_uretir():
    kayit = logging.LogRecord("test", logging.INFO, "", 1, "token=abc123", (), None)
    cikti = JsonLogFormatter().format(kayit)
    assert "abc123" not in cikti
