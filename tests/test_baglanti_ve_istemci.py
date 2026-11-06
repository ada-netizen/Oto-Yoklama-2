import os
import json
import pytest
from fastapi.testclient import TestClient
from api import app
from sistem_motoru import SistemMotoru

client = TestClient(app)

def test_baglanti_ayarlari_al_ve_kaydet(tmp_path):
    dosya = str(tmp_path / "test_baglanti.json")
    
    # 1. Dosya yokken varsayılan değerler
    varsayilan = SistemMotoru.baglanti_ayarlarini_al(dosya)
    assert varsayilan["mod"] == "otomatik"
    assert varsayilan["sunucu_adresi"] == ""

    # 2. Kaydetme
    yeni_ayar = {"mod": "istemci", "sunucu_adresi": "http://192.168.1.55:8000"}
    ok = SistemMotoru.baglanti_ayarlarini_kaydet(yeni_ayar, dosya)
    assert ok is True

    # 3. Yeniden okuma
    okunan = SistemMotoru.baglanti_ayarlarini_al(dosya)
    assert okunan["mod"] == "istemci"
    assert okunan["sunucu_adresi"] == "http://192.168.1.55:8000"

def test_api_baglanti_ayarlari_endpoint():
    res = client.get("/baglanti-ayarlari")
    assert res.status_code == 200
    data = res.json()
    assert data["basarili"] is True
    assert "ayarlar" in data
    assert "yerel_ip" in data
    assert "varsayilan_sunucu" in data

def test_api_baglanti_ayarlari_kaydet():
    payload = {"mod": "istemci", "sunucu_adresi": "http://192.168.1.99:8000"}
    res = client.post("/baglanti-ayarlari", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["basarili"] is True
    assert data["ayarlar"]["mod"] == "istemci"
    assert data["ayarlar"]["sunucu_adresi"] == "http://192.168.1.99:8000"

def test_api_baglanti_test_et_gecersiz():
    # Boş adres
    res = client.post("/baglanti-test-et", json={"sunucu_adresi": ""})
    assert res.status_code == 200
    assert res.json()["basarili"] is False

    # Ulaşılamayan adres
    res2 = client.post("/baglanti-test-et", json={"sunucu_adresi": "192.0.2.1:8999"})
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["basarili"] is False
    assert "192.0.2.1:8999" in data2["tam_adres"]

def test_udp_kesif_mantigi():
    import socket, threading, time
    from masaustu import udp_kesif_yanitlayici_baslat, agdaki_sunucuyu_bul

    test_port = 8019
    udp_kesif_yanitlayici_baslat(port=test_port)
    time.sleep(0.1)

    c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    c.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    c.settimeout(1.0)
    c.sendto(b"OTO_YOKLAMA_KESIF", ("127.0.0.1", test_port))
    resp, _ = c.recvfrom(1024)
    c.close()

    assert resp.startswith(b"OTO_YOKLAMA_SUNUCU|")
    assert b":8000" in resp

