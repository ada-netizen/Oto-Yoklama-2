import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from guncelleyici import surum_parse, surum_gecerli_mi, manifest_imza_yukunu_olustur, manifest_imzasini_dogrula


def test_surumler_sayisal_siralanir():
    assert surum_parse("v1.10") > surum_parse("v1.9")
    assert surum_parse("1.1") == surum_parse("v1.1")
    assert surum_gecerli_mi("v2.3.7")
    assert not surum_gecerli_mi("latest")

def test_manifest_imzasi_degisiklikte_reddedilir():
    manifest = {
        "version": "v2.3.7",
        "installer_url": "https://github.com/ada-netizen/Oto-Yoklama-2/releases/download/v2.3.7/setup.exe",
        "sha256": "a" * 64,
    }
    with pytest.raises(ValueError, match="imza"):
        manifest_imzasini_dogrula(manifest)
