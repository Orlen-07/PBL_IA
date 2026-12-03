import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SEED_DIR = BASE_DIR / "seed"
DB_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'inspections.db'}")
JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_hex(32)
JWT_ALG = "HS256"
JWT_TTL_MIN = int(os.getenv("JWT_TTL_MIN", "480"))
CORS_ORIGINS = [o for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o]
SIM_AUTOSTART = os.getenv("SIM_AUTOSTART", "1") == "1"
SIM_INTERVAL_S = float(os.getenv("SIM_INTERVAL_S", "4"))
# Demo users. Passwords come from env; if unset, a random one is used (login disabled in practice).
DEMO_USERS = [
    {"username": "admin", "password": os.getenv("DEMO_ADMIN_PASSWORD") or secrets.token_hex(16), "role": "admin", "name": "Administrador"},
    {"username": "operador", "password": os.getenv("DEMO_OPERATOR_PASSWORD") or secrets.token_hex(16), "role": "operator", "name": "Operador PC10"},
    {"username": "yo", "password": os.getenv("DEMO_QUICK_PASSWORD") or secrets.token_hex(16), "role": "admin", "name": "Acceso rápido"},
]
