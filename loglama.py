import json
import logging
import re
from logging.handlers import RotatingFileHandler
from datetime import datetime

_HASSAS_DESENLERI = (
    (re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s,;]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(token\s*[:=]\s*)[^\s,;]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)\b\d{11}\b"), "[TC_REDACTED]"),
)

def hassas_veriyi_maskele(mesaj):
    sonuc = str(mesaj)
    for desen, yerine in _HASSAS_DESENLERI:
        sonuc = desen.sub(yerine, sonuc)
    return sonuc


class JsonLogFormatter(logging.Formatter):
    """Makine tarafından ayrıştırılabilir, hassas veri içermeyen log formatı."""

    def format(self, record):
        return json.dumps(
            {
                "zaman": datetime.fromtimestamp(record.created).isoformat(timespec="seconds"),
                "seviye": record.levelname,
                "kaynak": record.name,
                "mesaj": hassas_veriyi_maskele(record.getMessage()),
            },
            ensure_ascii=False,
        )

def donen_log_handler(dosya_yolu="app.log"):
    handler = RotatingFileHandler(
        dosya_yolu, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(JsonLogFormatter())
    return handler
