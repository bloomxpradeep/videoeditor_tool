"""Save the product facts and download the product photos. No paid calls.

Claude reads the product page with WebFetch first and writes what it found to a JSON file, then runs:
  python3 fetch_product.py <workdir> <details.json>

details.json:
{
  "source_url": "https://...", "product": "...", "brand": "...", "price": "...", "offer": "...",
  "benefits": ["only what the page says", ...], "specs": {...}, "reviews": ["short real snippets", ...],
  "image_urls": ["https://.../main.jpg", ...], "brand_colors": ["#123456", ...], "logo_url": "https://..." (optional)
}
Editor uploads in input/ (jpg/png/webp) are added as product photos too, and come first.
Writes work/product/page.json, page.md, product_<n>.png (and logo.png).
"""
import json, os, shutil, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import magnific as M  # noqa: E402  (image helpers: sips on macOS, ffmpeg elsewhere)

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
IMG = (".jpg", ".jpeg", ".png", ".webp", ".avif", ".heic")


def to_png(src, dst):
    try:
        M.img_convert(src, dst)
        dims = list(M.img_size(dst))
    except Exception:  # noqa: BLE001 - unreadable or unsupported image: skip it
        return None
    if not os.path.exists(dst):
        return None
    if min(dims) < 300:
        os.remove(dst)
        return None
    return dims


def fetch(url, dst):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*,*/*"})
    with urllib.request.urlopen(req, timeout=60) as r, open(dst, "wb") as f:
        shutil.copyfileobj(r, f)


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    wd, details = os.path.abspath(sys.argv[1]), json.load(open(sys.argv[2]))
    out = os.path.join(wd, "work", "product")
    os.makedirs(out, exist_ok=True)
    for k in ("product", "benefits", "source_url"):
        if not details.get(k):
            print(f"WARN details has no {k}: ask the editor")
    n, saved = 0, []
    inp = os.path.join(wd, "input")
    for name in sorted(os.listdir(inp)) if os.path.isdir(inp) else []:
        if name.lower().endswith(IMG):
            n += 1
            dims = to_png(os.path.join(inp, name), os.path.join(out, f"product_{n}.png"))
            if dims:
                saved.append({"file": f"product_{n}.png", "from": f"input/{name}", "size": dims})
            else:
                n -= 1
    for url in details.get("image_urls", [])[:8]:
        tmp = os.path.join(out, "_dl")
        try:
            fetch(url, tmp)
        except Exception as e:  # noqa: BLE001
            print(f"skip {url[:80]}: {e}")
            continue
        n += 1
        dims = to_png(tmp, os.path.join(out, f"product_{n}.png"))
        os.remove(tmp)
        if dims:
            saved.append({"file": f"product_{n}.png", "from": url, "size": dims})
        else:
            n -= 1
            print(f"skip {url[:80]}: not an image or smaller than 300 px")
    if details.get("logo_url"):
        try:
            fetch(details["logo_url"], os.path.join(out, "_logo"))
            to_png(os.path.join(out, "_logo"), os.path.join(out, "logo.png"))
        except Exception as e:  # noqa: BLE001
            print(f"logo skipped: {e}")
        finally:
            if os.path.exists(os.path.join(out, "_logo")):
                os.remove(os.path.join(out, "_logo"))
    details["photos"] = saved
    json.dump(details, open(os.path.join(out, "page.json"), "w"), indent=2, ensure_ascii=False)
    md = [f"# {details.get('brand', '')} {details.get('product', '')}", f"Source: {details.get('source_url', '')}", "",
          f"Price: {details.get('price', '-')}  Offer: {details.get('offer', '-')}", "", "## Benefits (from the page)"]
    md += [f"- {b}" for b in details.get("benefits", [])]
    if details.get("reviews"):
        md += ["", "## Review snippets"] + [f"- {r}" for r in details["reviews"]]
    md += ["", "## Photos"] + [f"- {p['file']} ({p['size'][0]}x{p['size'][1]}) from {p['from']}" for p in saved]
    open(os.path.join(out, "page.md"), "w").write("\n".join(md) + "\n")
    print(f"saved {len(saved)} product photo(s) to work/product/; page.json + page.md written")
    if not saved:
        print("NO PRODUCT PHOTOS: ask the editor to upload product photos (drop them in the chat -> input/)")


if __name__ == "__main__":
    main()
