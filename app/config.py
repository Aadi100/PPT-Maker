"""All settings come from environment variables (or a .env file next to the app).

Nothing here holds a real key. Copy .env.example to .env on your server and fill it in.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if v[:1] in ('"', "'") and v.count(v[0]) >= 2:
            v = v[1:v.index(v[0], 1)]
        else:
            v = re.split(r"\s+#", v, 1)[0].strip() if not v.startswith("#") else ""
        os.environ.setdefault(k.strip(), v)


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def _bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Plan:
    """The slide maker's view of a shared Radixyn plan (limits come from app/shared/plans.py)."""
    name: str
    decks_per_month: int
    max_slides: int
    max_upload_mb: int
    max_source_pages: int
    pdf_export: bool
    watermark: bool
    brand_kit: bool
    api_access: bool
    images: bool
    price_usd: float


def plan_from_limits(name: str, lim: dict) -> Plan:
    return Plan(name, int(lim["decks"]), int(lim["max_slides"]), int(lim["max_upload_mb"]),
                int(lim["max_source_pages"]), bool(lim["pdf_export"]), bool(lim["watermark"]),
                bool(lim["brand_kit"]), bool(lim["api"]), bool(lim["images"]), float(lim["price_usd"]))


def all_plans() -> dict:
    from .shared.plans import PLANS
    return {k: plan_from_limits(k, v) for k, v in PLANS.items()}


def _shared(name: str, default: str = "") -> str:
    """Settings shared by every Radixyn tool use the RADIXYN_ prefix."""
    return os.environ.get(f"RADIXYN_{name}", default)


@dataclass
class Settings:
    data_dir: Path
    secret_key: str
    base_url: str
    # AI text provider: mock | deepseek
    ai_provider: str
    deepseek_api_key: str
    deepseek_model: str
    deepseek_base_url: str
    ai_timeout_s: int
    # images: auto | openverse | wikimedia | pexels | unsplash | pixabay | none
    image_source: str
    pexels_api_key: str
    images_enabled: bool
    unsplash_key: str
    pixabay_key: str
    # short video clips on picture slides (need a free Pexels or Pixabay key)
    videos_enabled: bool
    max_videos: int
    # export
    soffice_bin: str
    max_parallel_jobs: int
    previews: bool
    # shared Radixyn accounts and billing
    mongodb_uri: str
    mongodb_name: str
    accounts_db: str
    cookie_domain: str
    paddle_webhook_secret: str
    paddle_price_pro: str
    paddle_price_max: str
    paddle_client_token: str
    paddle_env: str
    gumroad_secret: str
    gumroad_product_pro: str
    gumroad_product_max: str
    gumroad_url_pro: str
    gumroad_url_max: str
    admin_token: str
    admin_emails: set
    allow_signup: bool
    plans: dict = field(default_factory=all_plans)

    @property
    def accounts_db_name(self) -> str:
        """The shared accounts database (a MongoDB database name). Same value in every Radixyn tool."""
        return self.accounts_db or "radixyn_accounts"

    @property
    def decks_dir(self) -> Path:
        return self.data_dir / "decks"

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"


def load_settings(env_file: Path | None = None) -> Settings:
    _load_dotenv(env_file or ROOT / ".env")
    data_dir = Path(os.environ.get("RS_DATA_DIR", ROOT / "data")).resolve()
    secret = _shared("SECRET") or os.environ.get("RS_SECRET_KEY", "")
    if not secret:
        # A dev-only key. Setup tells you to set RADIXYN_SECRET; sign-ins end on restart without it.
        secret = "dev-only-change-me"
    return Settings(
        data_dir=data_dir,
        secret_key=secret,
        base_url=os.environ.get("RS_BASE_URL", "http://localhost:8080").rstrip("/"),
        ai_provider=os.environ.get("RS_AI_PROVIDER", "mock").lower(),
        deepseek_api_key=os.environ.get("DEEPSEEK_API_KEY", ""),
        deepseek_model=os.environ.get("RS_DEEPSEEK_MODEL", "deepseek-flash"),
        deepseek_base_url=os.environ.get("RS_DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/"),
        ai_timeout_s=_int("RS_AI_TIMEOUT_S", 60),
        image_source=os.environ.get("RS_IMAGE_SOURCE", "auto").lower(),
        pexels_api_key=os.environ.get("PEXELS_API_KEY", ""),
        images_enabled=_bool("RS_IMAGES_ENABLED", True),
        unsplash_key=os.environ.get("UNSPLASH_ACCESS_KEY", ""),
        pixabay_key=os.environ.get("PIXABAY_API_KEY", ""),
        videos_enabled=_bool("RS_VIDEOS_ENABLED", True),
        max_videos=_int("RS_MAX_VIDEOS", 2),
        soffice_bin=os.environ.get("RS_SOFFICE", "") or find_soffice(),
        max_parallel_jobs=_int("RS_MAX_PARALLEL_JOBS", 2),
        previews=_bool("RS_PREVIEWS", True),
        mongodb_uri=os.environ.get("MONGODB_URI") or _shared("MONGODB_URI") or "mongodb://localhost:27017",
        mongodb_name=os.environ.get("RS_MONGODB_DB", "radixyn_slides"),
        accounts_db=_shared("ACCOUNTS_DB"),
        cookie_domain=_shared("COOKIE_DOMAIN"),
        paddle_webhook_secret=_shared("PADDLE_WEBHOOK_SECRET"),
        paddle_price_pro=_shared("PADDLE_PRICE_PRO"),
        paddle_price_max=_shared("PADDLE_PRICE_MAX"),
        paddle_client_token=_shared("PADDLE_CLIENT_TOKEN"),
        paddle_env=_shared("PADDLE_ENV", "sandbox"),
        gumroad_secret=_shared("GUMROAD_SECRET"),
        gumroad_product_pro=_shared("GUMROAD_PRODUCT_PRO"),
        gumroad_product_max=_shared("GUMROAD_PRODUCT_MAX"),
        gumroad_url_pro=_shared("GUMROAD_URL_PRO"),
        gumroad_url_max=_shared("GUMROAD_URL_MAX"),
        admin_token=os.environ.get("RS_ADMIN_TOKEN", ""),
        admin_emails={e.strip().lower() for e in os.environ.get("RS_ADMIN_EMAILS", "").split(",") if e.strip()},
        allow_signup=_bool("RS_ALLOW_SIGNUP", True),
    )


def find_soffice() -> str:
    """LibreOffice's command, also where the Windows and macOS installers put it without adding it to PATH."""
    import shutil
    for name in ("soffice", "libreoffice"):
        if shutil.which(name):
            return name
    cands = []
    for root in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        cands.append(os.path.join(root, "LibreOffice", "program", "soffice.exe"))
    cands.append("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    for c in cands:
        if os.path.exists(c):
            return c
    return "soffice"
