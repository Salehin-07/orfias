"""Shrink storefront photos and add WebP copies. Runs during the Docker build, not on your originals."""
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote

from PIL import Image, ImageOps

MAX_SIDE, QUALITY, MIN_BYTES = 1600, 78, 60_000


def optimise(path):
    size = path.stat().st_size
    if size < MIN_BYTES:
        return
    try:
        with Image.open(path) as original:
            original.draft("RGB", (MAX_SIDE, MAX_SIDE))  # much faster for large JPEGs
            image = ImageOps.exif_transpose(original)
            image.thumbnail((MAX_SIDE, MAX_SIDE))
        if path.suffix.lower() in (".jpg", ".jpeg"):
            out = BytesIO()
            image.convert("RGB").save(out, "JPEG", quality=QUALITY, optimize=True, progressive=True)
            if out.tell() < size:
                path.write_bytes(out.getvalue())
        webp = path.with_name(path.name + ".webp")
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGBA")
        image.save(webp, "WEBP", quality=QUALITY, method=3)
        if webp.stat().st_size >= path.stat().st_size:
            webp.unlink()
    except (OSError, ValueError) as error:  # leave anything unreadable as it is
        print(f"skipped {path}: {error}")


def used_names(root):
    """File names the pages and styles mention; WordPress left many sizes that nothing shows."""
    names = set()
    for page in root.rglob("*"):
        if page.suffix.lower() in (".html", ".css", ".js"):
            text = unquote(page.read_text(encoding="utf-8", errors="ignore"))
            names.update(re.findall(r"([^/\\\s\"'(),=]+\.(?:jpe?g|png))", text, re.IGNORECASE))
    return names


if __name__ == "__main__":
    root = Path(sys.argv[1])
    names = used_names(root)
    files = [p for p in root.rglob("*") if p.name in names]
    with ProcessPoolExecutor(max_workers=2) as pool:
        list(pool.map(optimise, files, chunksize=8))
    print(f"optimised {len(files)} images")
