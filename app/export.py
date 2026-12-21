"""PDF and preview images, made by LibreOffice (headless) from the .pptx, so the PDF matches the file."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

# LibreOffice uses a lot of memory per process; on a 12 GB CPU server, two at a time is plenty.
_sema = threading.BoundedSemaphore(2)


class ExportError(RuntimeError):
    pass


def pptx_to_pdf(pptx: Path, out_pdf: Path, soffice: str = "soffice", timeout: int = 180) -> Path:
    if not shutil.which(soffice):
        raise ExportError("LibreOffice (soffice) is not installed on the server.")
    with _sema, tempfile.TemporaryDirectory(prefix="rs-lo-") as tmp:
        profile = Path(tmp) / "profile"
        cmd = [soffice, f"-env:UserInstallation={profile.resolve().as_uri()}", "--headless", "--norestore",
               "--convert-to", "pdf", "--outdir", tmp, str(pptx)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ExportError("PDF conversion timed out.")
        produced = Path(tmp) / (pptx.stem + ".pdf")
        if r.returncode != 0 or not produced.exists():
            raise ExportError(f"PDF conversion failed: {r.stderr.strip()[:300]}")
        out_pdf.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(produced), out_pdf)
    return out_pdf


def pdf_to_pngs(pdf: Path, out_dir: Path, width: int = 640) -> list[Path]:
    """Preview thumbnails, one per slide. Needs pdftoppm (poppler-utils); returns [] if it's missing."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("slide-*.png"):
        old.unlink()
    if not shutil.which("pdftoppm"):
        return _pdf_to_pngs_pdfium(pdf, out_dir, width)
    subprocess.run(["pdftoppm", "-png", "-scale-to-x", str(width), "-scale-to-y", "-1", str(pdf),
                    str(out_dir / "slide")], capture_output=True, timeout=120)
    return sorted(out_dir.glob("slide-*.png"))


def _pdf_to_pngs_pdfium(pdf: Path, out_dir: Path, width: int) -> list[Path]:
    """The same slide images without poppler, with pypdfium2 (a pip package that works on Windows too)."""
    try:
        import pypdfium2 as pdfium
    except ImportError:
        return []
    doc = pdfium.PdfDocument(str(pdf))
    n = len(doc)
    pad = len(str(n))
    out = []
    try:
        for i in range(n):
            page = doc[i]
            scale = width / page.get_width()
            img = page.render(scale=scale).to_pil()
            p = out_dir / f"slide-{str(i + 1).zfill(pad)}.png"     # the same names pdftoppm gives
            img.save(p)
            out.append(p)
            page.close()
    finally:
        doc.close()
    return out
