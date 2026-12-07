import os
from pathlib import Path
from pydantic import BaseModel
from dotenv import load_dotenv

# Load both backend/.env and root .env (root .env takes precedence when edited)
env_path = Path(__file__).resolve().parent.parent / ".env"
root_env_path = Path(__file__).resolve().parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(dotenv_path=env_path)
if root_env_path.exists():
    load_dotenv(dotenv_path=root_env_path, override=True)
if not env_path.exists() and not root_env_path.exists():
    load_dotenv()


def _collect_groq_keys() -> list[str]:
    keys: list[str] = []
    for raw in [
        os.getenv("GROQ_API_KEY", ""),
        os.getenv("GROQ_API_KEY_2", ""),
        os.getenv("GROQ_API_KEY_3", ""),
        *os.getenv("GROQ_API_KEYS", "").split(","),
    ]:
        k = raw.strip()
        if k and k not in keys:
            keys.append(k)
    return keys


class Settings(BaseModel):
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_api_keys: list[str] = _collect_groq_keys()
    database_url: str = os.getenv("DATABASE_URL", "postgresql://postgres:postgrespassword@localhost:5432/sketch2tikz")
    supabase_url: str = os.getenv("SUPABASE_URL", "")
    supabase_key: str = os.getenv("SUPABASE_KEY", "")
    supabase_bucket: str = os.getenv("SUPABASE_BUCKET", "sketch2tikz-storage")
    storage_dir: Path = Path(__file__).resolve().parent.parent / "storage"


settings = Settings()
settings.storage_dir.mkdir(parents=True, exist_ok=True)
