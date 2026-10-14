"""
Re-OCR of pages whose embedded text layer is unusable (mostly tables).

Steps per page
--------------
1. ``pdftoppm`` renders the page to a 300-dpi grayscale image.
2. ``detect_rotation`` works out whether the page is printed sideways (by
   test-OCRing a small crop at 0/90/270 degrees); Pillow rotates it upright.
3. Tesseract OCRs the upright image once, writing both plain text (for search)
   and TSV word boxes (for rebuilding table rows/columns in ``tables.py``).

Results are cached on disk (``<db dir>/ocr_cache/``) keyed by the PDF's
size+mtime and page number, so re-running the build never repeats OCR work.
Pages are processed in parallel, one Tesseract thread per worker
(``OMP_THREAD_LIMIT=1``), which is much faster than letting Tesseract
multi-thread a single page.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from .preprocessing import prepare_image

Image.MAX_IMAGE_PIXELS = None
_ENV = {**os.environ, "OMP_THREAD_LIMIT": "1"}
# Bump when OCR logic changes, so stale cached results are not reused.
OCR_VERSION = 2


def file_key(pdf: str) -> str:
    st = os.stat(pdf)
    return hashlib.sha1(f"{Path(pdf).name}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:16]


def _render(pdf: str, page: int, dpi: int, out_prefix: str) -> str:
    subprocess.run(
        ["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(dpi), "-gray",
         "-png", "-singlefile", pdf, out_prefix],
        check=True, capture_output=True,
    )
    return out_prefix + ".png"


_GOOD_TOKEN = re.compile(r"^([A-Za-z][a-z]{2,}|\d[\d,.]*\d)[.,;:]?$")


def _orientation_score(im: Image.Image) -> int:
    """How much confident, sensible text Tesseract finds in this image."""
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        im.save(tmp.name)
    try:
        out = subprocess.run(["tesseract", tmp.name, "-", "--psm", "6", "tsv"],
                             capture_output=True, text=True, env=_ENV, timeout=120).stdout
    finally:
        os.unlink(tmp.name)
    score = 0
    for line in out.splitlines()[1:]:
        f = line.split("\t")
        if len(f) == 12 and f[0] == "5" and float(f[10]) > 60 and _GOOD_TOKEN.match(f[11]):
            score += len(f[11])
    return score


def detect_rotation(img_path: str) -> int:
    """Degrees to rotate *clockwise* to make the page upright (0, 90 or 270).

    Tesseract's built-in orientation detector (``--psm 0``) proved unreliable on
    these scans (it gave different answers at different resolutions, and some
    pages have an upright header above a sideways table body). Instead we OCR a
    small crop from the middle of the page at 0 and 90 degrees (if that is
    inconclusive, the whole page at half resolution at 0/90/270) and keep the orientation that yields the most
    confident words/numbers. Tested correct on every page checked; ~2-4 s/page.
    """
    with Image.open(img_path) as im:
        w, h = im.size
        crop = im.crop((int(w * .3), int(h * .35), int(w * .7), int(h * .65)))
        half = im.resize((w // 2, h // 2))
    scores = {a: _orientation_score(crop.rotate(-a, expand=True)) for a in (0, 90)}
    hi, lo = max(scores.values()), min(scores.values())
    if hi >= 50 and hi >= 3 * lo:
        return max(scores, key=scores.get)
    # Inconclusive (e.g. tiny dense figures in the middle): score the whole
    # page at half resolution instead, in all three orientations.
    scores = {a: _orientation_score(half.rotate(-a, expand=True)) for a in (0, 90, 270)}
    return max(scores, key=scores.get)


def ocr_page(pdf: str, page: int, cache_dir: str, dpi: int = 300) -> dict:
    """OCR one page; returns {'page', 'rotation', 'text', 'tsv'}. Cached."""
    cache = Path(cache_dir) / f"{file_key(pdf)}_v{OCR_VERSION}_p{page:04d}.json"
    if cache.exists():
        return json.loads(cache.read_text())

    with tempfile.TemporaryDirectory() as td:
        img = _render(pdf, page, dpi, os.path.join(td, "page"))
        rot = detect_rotation(img)
        with Image.open(img) as im:
            im = prepare_image(im)                       # light cleanup (preprocessing.py)
            if rot:
                im = im.rotate(-rot, expand=True, fillcolor=255)  # PIL rotates counter-clockwise
            im.save(img)
        base = os.path.join(td, "ocr")
        subprocess.run(
            ["tesseract", img, base, "--psm", "6",
             "-c", "preserve_interword_spaces=1", "txt", "tsv"],
            check=True, capture_output=True, env=_ENV,
        )
        text = Path(base + ".txt").read_text(errors="replace")
        tsv = Path(base + ".tsv").read_text(errors="replace")

    result = {"page": page, "rotation": rot, "text": text, "tsv": tsv}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(result))
    return result


def _worker(args):
    pdf, page, cache_dir, dpi = args
    try:
        return ocr_page(pdf, page, cache_dir, dpi)
    except Exception as e:  # keep the batch going; report the failure
        return {"page": page, "error": str(e)}


def ocr_pages(pdf: str, pages: list[int], cache_dir: str, workers: int, dpi: int = 300):
    """Yield OCR results for many pages of one PDF in parallel."""
    from multiprocessing import Pool

    jobs = [(pdf, p, cache_dir, dpi) for p in pages]
    if workers <= 1 or len(jobs) == 1:
        for j in jobs:
            yield _worker(j)
        return
    with Pool(workers) as pool:
        yield from pool.imap_unordered(_worker, jobs)
