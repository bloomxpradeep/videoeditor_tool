"""Pixabay stock video: the free B-roll fallback when Magnific stock has no good match or no API access.

House rules (from https://pixabay.com/api/docs/):
- Key in ~/.pixabay_key (query param key=). Never printed or logged.
- 100 requests / 60 s per key. Search responses must be cached 24 h (cache in ~/.cache/pixabay/).
- No systematic mass downloads: download only the clips you picked. No hotlinking: clips go to local disk.
- Keep the credit (pageURL, user) in the .json sidecar next to each clip.
- The video API has no orientation filter: most hits are 16:9, so prefer portrait ones or crop to 9:16.
- AI_AD_DRY_RUN=1 (or --dry-run) makes no network calls.

Usage:
  python3 pixabay.py search "indian man office laptop" [--n 10] [--min-height 1080] [--order popular|latest] [--category people]
  python3 pixabay.py get <id> <out.mp4> [--max-height 2160]

Python 3 stdlib only.
"""
import argparse, hashlib, json, os, re, shutil, sys, time, urllib.error, urllib.parse, urllib.request

API = "https://pixabay.com/api/videos/"
KEY_FILE = os.path.expanduser("~/.pixabay_key")
CACHE = os.path.expanduser("~/.cache/pixabay")
CACHE_TTL = 24 * 3600
UA = "reel-studio-broll/1.0"
SIZES = ("large", "medium", "small", "tiny")


def dry_run():
    return os.environ.get("AI_AD_DRY_RUN") == "1" or "--dry-run" in sys.argv


def _key():
    try:
        k = open(KEY_FILE).read().strip()
    except FileNotFoundError:
        k = ""
    if not k:
        raise SystemExit("No Pixabay key: log in at pixabay.com, copy the key from pixabay.com/api/docs/, "
                         "and save it as one line in ~/.pixabay_key (chmod 600).")
    return k


def _scrub(text):
    return re.sub(r"key=[^&\s]+", "key=***", str(text))


def _get_json(params):
    """GET the video endpoint with a 24 h disk cache. The key is not part of the cache name."""
    tag = hashlib.sha1(json.dumps(params, sort_keys=True).encode()).hexdigest()
    path = os.path.join(CACHE, tag + ".json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < CACHE_TTL:
        with open(path) as f:
            return json.load(f)
    url = API + "?" + urllib.parse.urlencode({"key": _key(), **params})
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt == 1:
                wait = int(e.headers.get("X-RateLimit-Reset", "60") or 60)
                print(f"pixabay: rate limit hit, waiting {wait}s", file=sys.stderr)
                time.sleep(min(wait, 90))
                continue
            body = e.read().decode(errors="replace")[:200]
            raise SystemExit(_scrub(f"pixabay: HTTP {e.code} {body}"))
        except urllib.error.URLError as e:
            raise SystemExit(_scrub(f"pixabay: {e.reason}"))
    os.makedirs(CACHE, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f)
    return data


def search(q, per_page=20, min_height=1080, order="popular", category=None, video_type="film"):
    if dry_run():
        return [{"id": 0, "pageURL": "https://pixabay.com/videos/dry-run/", "user": "dry-run", "tags": q,
                 "duration": 10, "videos": {"medium": {"url": "dry-run", "width": 1920, "height": 1080, "size": 1,
                                                       "thumbnail": ""}}}]
    params = {"q": q[:100], "per_page": max(3, min(200, per_page)), "min_height": min_height,
              "order": order, "video_type": video_type, "safesearch": "true"}
    if category:
        params["category"] = category
    return _get_json(params).get("hits", [])


def by_id(vid):
    if dry_run():
        return search("dry-run")[0]
    hits = _get_json({"id": str(vid)}).get("hits", [])
    if not hits:
        raise SystemExit(f"pixabay: no video with id {vid}")
    return hits[0]


def best_rendition(hit, max_height=2160):
    """Largest rendition with a real url whose short side fits max_height (2160 = up to 4K)."""
    best = None
    for name in SIZES:
        v = (hit.get("videos") or {}).get(name) or {}
        if not v.get("url") or not v.get("size"):
            continue
        if min(v["width"], v["height"]) > max_height:
            continue
        if best is None or v["width"] * v["height"] > best[1]["width"] * best[1]["height"]:
            best = (name, v)
    return best


def portrait(hit):
    r = best_rendition(hit) or (None, {"width": 1, "height": 0})
    return r[1]["height"] > r[1]["width"]


def download(hit, out_path, max_height=2160):
    r = best_rendition(hit, max_height)
    if r is None:
        raise SystemExit(f"pixabay: video {hit.get('id')} has no downloadable rendition")
    name, v = r
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    if dry_run():
        open(out_path, "wb").close()
    else:
        req = urllib.request.Request(v["url"], headers={"User-Agent": UA})
        tmp = out_path + ".part"
        with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as f:
            shutil.copyfileobj(resp, f)
        os.replace(tmp, out_path)
    meta = {"source": "pixabay", "id": hit.get("id"), "pageURL": hit.get("pageURL"), "user": hit.get("user"),
            "tags": hit.get("tags"), "rendition": name, "width": v["width"], "height": v["height"],
            "duration": hit.get("duration"), "downloaded": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(out_path + ".json", "w") as f:
        json.dump(meta, f, indent=2)
    return meta


def main():
    ap = argparse.ArgumentParser(description="Pixabay stock video search/download (free B-roll fallback)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("q")
    s.add_argument("--n", type=int, default=10)
    s.add_argument("--min-height", type=int, default=1080)
    s.add_argument("--order", choices=["popular", "latest"], default="popular")
    s.add_argument("--category")
    s.add_argument("--dry-run", action="store_true")
    g = sub.add_parser("get")
    g.add_argument("id")
    g.add_argument("out")
    g.add_argument("--max-height", type=int, default=2160)
    g.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if a.cmd == "search":
        hits = search(a.q, per_page=max(a.n, 3), min_height=a.min_height, order=a.order, category=a.category)
        hits.sort(key=lambda h: not portrait(h))  # portrait clips first
        for h in hits[:a.n]:
            r = best_rendition(h)
            wh = f"{r[1]['width']}x{r[1]['height']}" if r else "-"
            thumb = r[1].get("thumbnail", "") if r else ""
            print(f"{h['id']}\t{wh}\t{h.get('duration')}s\t{'PORTRAIT' if portrait(h) else 'landscape'}"
                  f"\t{h.get('tags')}\t{thumb}")
        if not hits:
            print("no hits", file=sys.stderr)
    else:
        meta = download(by_id(a.id), a.out, a.max_height)
        print(f"{a.out}\t{meta['width']}x{meta['height']}\t{meta['duration']}s\tby {meta['user']} {meta['pageURL']}")


if __name__ == "__main__":
    main()
