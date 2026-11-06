import sqlite3

from veritabani import VeritabaniYoneticisi


def test_legacy_database_migration_creates_versioned_state(tmp_path):
    db_path = tmp_path / "legacy.db"
    connection = sqlite3.connect(db_path)
    connection.execute("CREATE TABLE ogrenciler (no TEXT, ad_soyad TEXT, sube TEXT)")
    connection.execute("PRAGMA user_version = 1")
    connection.commit()
    connection.close()

    db = VeritabaniYoneticisi(str(db_path))
    assert db.cursor.execute("PRAGMA user_version").fetchone()[0] == 2
    assert db.cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='sistem_durum_kayitlari'"
    ).fetchone()
    assert list((tmp_path / "migrasyon_yedekleri").glob("db_oncesi_*.db"))
    db.kapat()
