import io
import os
import sys
from pathlib import Path

import pytest
from PIL import Image

os.environ["RS_NO_AUTOAPP"] = "1"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import load_settings  # noqa: E402
from app.models import ImageRef  # noqa: E402
from app import images as img_mod  # noqa: E402


def jpeg_bytes(w=1600, h=1000, color=(40, 120, 180)):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, "JPEG")
    return buf.getvalue()


class FakeImages(img_mod.ImageSource):
    name = "fake"

    def __init__(self):
        self.queries = []

    def search(self, query, n=5):
        self.queries.append(query)
        return [ImageRef(url=f"https://img.example/{query.replace(' ', '_')}/{i}.jpg", title=f"{query} {i}",
                         creator="Test Person", license="CC BY 4.0", license_url="https://creativecommons.org/licenses/by/4.0/",
                         landing_url=f"https://img.example/page/{i}") for i in range(3)]


@pytest.fixture
def settings(tmp_path, monkeypatch):
    for k in list(os.environ):
        if k.startswith(("RS_", "RADIXYN_", "DEEPSEEK_", "PEXELS_", "UNSPLASH_", "PIXABAY_")) and k != "RS_NO_AUTOAPP":
            monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("RS_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("RS_AI_PROVIDER", "mock")
    monkeypatch.setenv("RS_IMAGE_SOURCE", "none")
    monkeypatch.setenv("RS_PREVIEWS", "0")   # slide images need LibreOffice; one test turns them on
    monkeypatch.setenv("RADIXYN_SECRET", "test-secret")
    monkeypatch.setenv("MONGODB_URI", f"mongomock://{tmp_path.name}")   # in-memory fake MongoDB, one per test
    monkeypatch.setenv("RADIXYN_ACCOUNTS_DB", "test_accounts")
    monkeypatch.setenv("RS_ADMIN_TOKEN", "admin-test")
    monkeypatch.setenv("RADIXYN_PADDLE_WEBHOOK_SECRET", "pdl_ntfset_test")
    monkeypatch.setenv("RADIXYN_PADDLE_PRICE_PRO", "pri_pro")
    monkeypatch.setenv("RADIXYN_PADDLE_PRICE_MAX", "pri_max")
    monkeypatch.setenv("RADIXYN_GUMROAD_SECRET", "gum-secret")
    monkeypatch.setenv("RADIXYN_GUMROAD_PRODUCT_PRO", "gum_pro")
    return load_settings(env_file=tmp_path / "none.env")


@pytest.fixture
def fake_images(monkeypatch):
    monkeypatch.setattr(img_mod, "download", lambda url, timeout=20.0: jpeg_bytes())
    return FakeImages()
