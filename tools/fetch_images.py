"""Download small, local, CC0 photographs for the cognitive activities.

This script is a build-time helper, not part of the running application.  It
uses the free Openverse API (no key, no billing) and stores a cropped 3:2 JPEG
for each item, plus an attribution file.  If the download fails the application
still works because the browser falls back to the emoji shown in games.py.

Run from the project root:
    python tools/fetch_images.py
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import requests
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "static" / "images"
API = "https://api.openverse.org/v1/images/"

# path -> (search query, preferred result index)
MANIFEST = {
    "objects/apple.jpg": ("red apple fruit", 0),
    "objects/cup.jpg": ("ceramic coffee cup", 2),
    "objects/key.jpg": ("house keys", 0),
    "objects/book.jpg": ("open book", 1),
    "objects/flower.jpg": ("yellow flower garden", 2),
    "objects/clock.jpg": ("wall clock", 0),
    "objects/ball.jpg": ("soccer ball", 0),
    "objects/hat.jpg": ("straw hat", 1),
    "objects/bread.jpg": ("bread loaf", 2),
    "objects/phone.jpg": ("smartphone mobile", 1),
    "objects/car.jpg": ("red car", 1),
    "objects/fish.jpg": ("goldfish water", 0),
    "routines/wake_up.jpg": ("sunrise through window", 0),
    "routines/brush_teeth.jpg": ("toothbrush bathroom", 0),
    "routines/breakfast.jpg": ("breakfast bowl table", 0),
    "routines/walk.jpg": ("person walking park path", 0),
    "routines/tea.jpg": ("cup of tea", 0),
    "routines/read.jpg": ("reading book chair", 0),
    "routines/lunch.jpg": ("lunch plate table", 0),
    "routines/rest.jpg": ("sofa living room", 0),
    "routines/dinner.jpg": ("dinner table food", 0),
    "routines/sleep.jpg": ("bed bedroom", 0),
    "memories/family_photo.jpg": ("family photo album", 0),
    "memories/wedding.jpg": ("wedding rings", 0),
    "memories/festival.jpg": ("diwali lamps", 0),
    "memories/kitchen.jpg": ("home kitchen", 0),
    "memories/garden.jpg": ("home garden flowers", 0),
    "memories/temple.jpg": ("hindu temple", 0),
    "memories/music.jpg": ("acoustic guitar music", 0),
    "memories/cooking.jpg": ("cooking together kitchen", 0),
    "memories/childhood_home.jpg": ("old house home", 0),
    "memories/picnic.jpg": ("picnic food", 0),
    "pairs/tea.jpg": ("cup of tea", 1),
    "pairs/lock.jpg": ("padlock", 0),
    "pairs/toothbrush.jpg": ("toothbrush", 0),
    "pairs/toothpaste.jpg": ("toothpaste tube", 0),
    "pairs/reading.jpg": ("reading glasses", 0),
    "pairs/shoe.jpg": ("leather shoe", 0),
    "pairs/sock.jpg": ("pair of socks", 0),
    "pairs/pen.jpg": ("ballpoint pen", 0),
    "pairs/paper.jpg": ("blank paper", 0),
}

# Hand-picked replacements for images whose first search result was not a good
# match.  These are still CC0; the metadata is kept for the attribution file.
OVERRIDES = {
    "memories/childhood_home.jpg": {
        "title": "Otford Palace Castle Cottages",
        "creator": "Flickr contributor",
        "license": "cc0",
        "url": "https://live.staticflickr.com/65535/52388747751_064cb05439_b.jpg",
        "source": "https://www.flickr.com/photos/89918055@N05/52388747751",
    },
    "memories/cooking.jpg": {
        "title": "Pasta Flour",
        "creator": "StockSnap",
        "license": "cc0",
        "url": "https://cdn.stocksnap.io/img-thumbs/960w/I4MIIMHZ5M.jpg",
        "source": "https://stocksnap.io/photo/pasta-flour-I4MIIMHZ5M",
    },
    "memories/festival.jpg": {
        "title": "Diwali Diya - Small Bowl-like Lamps Made of Mud",
        "creator": "Flickr contributor",
        "license": "cc0",
        "url": "https://live.staticflickr.com/4869/31973396168_174d22ab2d_b.jpg",
        "source": "https://www.flickr.com/photos/143413219@N06/31973396168",
    },
    "memories/kitchen.jpg": {
        "title": "Sunlit Kitchen Serenity",
        "creator": "Flickr contributor",
        "license": "cc0",
        "url": "https://live.staticflickr.com/65535/54628881112_2d16e637a5_b.jpg",
        "source": "https://www.flickr.com/photos/28826830@N00/54628881112",
    },
    "memories/wedding.jpg": {
        "title": "Bride Groom",
        "creator": "StockSnap",
        "license": "cc0",
        "url": "https://cdn.stocksnap.io/img-thumbs/960w/DTKNL1GBYT.jpg",
        "source": "https://stocksnap.io/photo/bride-groom-DTKNL1GBYT",
    },
    "objects/fish.jpg": {
        "title": "Goldfish aquarium",
        "creator": "Flickr contributor",
        "license": "cc0",
        "url": "https://live.staticflickr.com/65535/52322758877_299b16dfc4_b.jpg",
        "source": "https://www.flickr.com/photos/196406308@N04/52322758877",
    },
    "pairs/lock.jpg": {
        "title": "Padlock Lock",
        "creator": "StockSnap",
        "license": "cc0",
        "url": "https://cdn.stocksnap.io/img-thumbs/960w/4YOS7QUWRV.jpg",
        "source": "https://stocksnap.io/photo/padlock-lock-4YOS7QUWRV",
    },
    "pairs/reading.jpg": {
        "title": "Eyeglasses Book",
        "creator": "StockSnap",
        "license": "cc0",
        "url": "https://cdn.stocksnap.io/img-thumbs/960w/OU5DSWRBTQ.jpg",
        "source": "https://stocksnap.io/photo/eyeglasses-book-OU5DSWRBTQ",
    },
    "pairs/tea.jpg": {
        "title": "Tea Coffee",
        "creator": "StockSnap",
        "license": "cc0",
        "url": "https://cdn.stocksnap.io/img-thumbs/960w/B3DLIZ3ECI.jpg",
        "source": "https://stocksnap.io/photo/tea-coffee-B3DLIZ3ECI",
    },
    "routines/read.jpg": {
        "title": "Person reading a book outside",
        "creator": "Rawpixel / public domain",
        "license": "cc0",
        "url": "https://images.rawpixel.com/editor_1024/czNmcy1wcml2YXRlL3Jhd3BpeGVsX2ltYWdlcy93ZWJzaXRlX2NvbnRlbnQvbHIvbnMyODgtaW1hZ2Uta3d2eWF2ZzEuanBn.jpg",
        "source": "https://www.rawpixel.com/image/5926283/photo-image-book-public-domain-hands",
    },
    "routines/rest.jpg": {
        "title": "House Interior - person resting on a sofa",
        "creator": "StockSnap",
        "license": "cc0",
        "url": "https://cdn.stocksnap.io/img-thumbs/960w/XHUYQFB7NB.jpg",
        "source": "https://stocksnap.io/photo/house-interior-XHUYQFB7NB",
    },
    "routines/sleep.jpg": {
        "title": "Woman sleeping in bed",
        "creator": "StockSnap",
        "license": "cc0",
        "url": "https://cdn.stocksnap.io/img-thumbs/960w/MVXBTWQR0H.jpg",
        "source": "https://stocksnap.io/photo/woman-bed-MVXBTWQR0H",
    },
    "routines/tea.jpg": {
        "title": "Tea Coffee",
        "creator": "StockSnap",
        "license": "cc0",
        "url": "https://cdn.stocksnap.io/img-thumbs/960w/B3DLIZ3ECI.jpg",
        "source": "https://stocksnap.io/photo/tea-coffee-B3DLIZ3ECI",
    },
    "routines/lunch.jpg": {
        "title": "Kerala thali meal",
        "creator": "WordPress Photo contributor",
        "license": "cc0",
        "url": "https://pd.w.org/2024/02/81665c4d9e0f22c31.71586250-1900x2048.jpeg",
        "source": "https://wordpress.org/photos/photo/81665c4d9e/",
    },
    "routines/dinner.jpg": {
        "title": "Bowl of soup with bread",
        "creator": "StockSnap",
        "license": "cc0",
        "url": "https://cdn.stocksnap.io/img-thumbs/960w/WOZ7PQGMMI.jpg",
        "source": "https://stocksnap.io/photo/bowl-soup-WOZ7PQGMMI",
    },
}

HEADERS = {"User-Agent": "CareVoice-MindCare-image-fetch/1.0 (local educational project)"}


def search(query: str, attempts: int = 3) -> list[dict]:
    for attempt in range(attempts):
        try:
            r = requests.get(
                API,
                params={
                    "q": query,
                    "license": "cc0",
                    "page_size": 8,
                    "category": "photograph",
                },
                headers=HEADERS,
                timeout=30,
            )
            if r.status_code == 429:
                time.sleep(5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json().get("results", [])
        except requests.RequestException:
            time.sleep(2 * (attempt + 1))
    return []


def choose(results: list[dict], preferred: int) -> dict | None:
    # Prefer the requested rank, then any landscape-ish image at least 600px wide.
    ordered = results[preferred:] + results[:preferred]
    for item in ordered:
        w, h = item.get("width") or 0, item.get("height") or 0
        if w >= 600 and h >= 400 and item.get("url"):
            return item
    return next((x for x in ordered if x.get("url")), None)


def download(item: dict, destination: Path) -> bool:
    url = item["url"]
    try:
        r = requests.get(url, headers=HEADERS, timeout=45)
        r.raise_for_status()
        tmp = destination.with_suffix(".download")
        tmp.write_bytes(r.content)
        with Image.open(tmp) as img:
            img = img.convert("RGB")
            img = ImageOps.fit(img, (640, 420), method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))
            img.save(destination, "JPEG", quality=82, optimize=True, progressive=True)
        tmp.unlink(missing_ok=True)
        return True
    except Exception as exc:  # noqa: BLE001 - build helper, report and continue
        print(f"  ! failed {destination.name}: {exc}")
        destination.unlink(missing_ok=True)
        return False


def main() -> None:
    IMAGES.mkdir(parents=True, exist_ok=True)
    attribution_file = IMAGES / "attribution.json"
    attribution = []
    if attribution_file.exists():
        try:
            attribution = json.loads(attribution_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            attribution = []
    failures = []
    for index, (relative, (query, preferred)) in enumerate(MANIFEST.items(), 1):
        destination = IMAGES / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        override = OVERRIDES.get(relative)
        if destination.exists() and destination.stat().st_size > 2000 and not override:
            print(f"[{index}/{len(MANIFEST)}] keep {relative}")
            continue
        if override:
            print(f"[{index}/{len(MANIFEST)}] {relative}  <- hand-picked CC0")
            item = override
        else:
            print(f"[{index}/{len(MANIFEST)}] {relative}  <- {query!r}")
            results = search(query)
            item = choose(results, preferred)
        if not item or not download(item, destination):
            failures.append(relative)
            continue
        attribution = [row for row in attribution if row.get("file") != relative]
        attribution.append(
            {
                "file": relative,
                "title": item.get("title"),
                "creator": item.get("creator"),
                "license": item.get("license"),
                "source": item.get("foreign_landing_url") or item.get("url"),
                "provider": item.get("provider"),
            }
        )
        time.sleep(1.2)

    lines = [
        "# Image credits",
        "",
        "All bundled photographs are CC0 (public domain dedication) from Openverse /",
        "the providers listed below. They are stored locally so the application needs",
        "no image API at runtime. If an image is missing, the interface falls back to",
        "the large emoji defined in `games.py`.",
        "",
        "| File | Title | Creator | License | Source |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in attribution:
        lines.append(
            f"| `{row['file']}` | {row['title']} | {row['creator']} | {row['license']} | {row['source']} |"
        )
    (IMAGES / "ATTRIBUTION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (IMAGES / "attribution.json").write_text(json.dumps(attribution, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nDone. {len(attribution)} downloaded, {len(failures)} failed.")
    if failures:
        print("Failed:", ", ".join(failures))


if __name__ == "__main__":
    main()
