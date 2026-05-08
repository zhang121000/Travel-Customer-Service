import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

from ai.conf.config import DBConfig

_db = DBConfig()
DB_CONFIG = {
    "host": _db.host,
    "port": _db.port,
    "user": _db.user,
    "password": _db.password,
    "database": _db.database,
    "charset": _db.charset,
    "autocommit": False,
}

APP_PORT = int(os.environ["APP_PORT"])
DEMO_PAYMENT_SIGNATURE = os.environ.get("DEMO_PAYMENT_SIGNATURE", "mock-payment-signature")
