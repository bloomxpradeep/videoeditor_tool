"""Shared helper for the AI product ad pipeline: Magnific submit/poll, the credit ledger, and the dry-run switch.

House rules (see studio/skills/ai-product-ad/SKILL.md):
- Key in ~/.magnific_key (header x-magnific-api-key). Never printed or logged.
- Creating a task costs credits: no automatic retries. Polling is free.
- Every task is written to <workdir>/work/analysis/credits_ledger.txt.
- AI_AD_DRY_RUN=1 (or --dry-run on any script) makes no network calls: mock task IDs, placeholder media.

Python 3 stdlib only.
"""
import json, os, shutil, subprocess, sys, threading, time, urllib.error, urllib.request

API = "https://api.magnific.com"

# Endpoints + rough credit cost per unit. "verified" means checked against docs.magnific.com.
# Unverified models stay off until a docs check: flip verified only after reading their API reference page.
MODELS = {
    "mystic":      {"path": "/v1/ai/mystic", "unit": "image", "cr": 50, "verified": True},
    # FLUX.2 Klein: up to 4 base64 reference images (input_image, input_image_2..4), aspect_ratio social_story_9_16, resolution 1k/2k.
    # Credit price not in the docs: 40 is a guess; correct it after the first real task.
    "flux-klein":  {"path": "/v1/ai/text-to-image/flux-2-klein", "unit": "image", "cr": 40, "verified": True},
    # Kling 2.6: create on .../kling-v2-6-pro, but task status lives on .../kling-v2-6/<id> (the -pro path 404s).
    "kling-2.6":   {"path": "/v1/ai/image-to-video/kling-v2-6-pro", "poll_path": "/v1/ai/image-to-video/kling-v2-6",
                    "unit": "clip5s", "cr": 325, "verified": True},
    "kling-2.5":   {"path": "/v1/ai/image-to-video/kling-v2-5-pro", "unit": "clip5s", "cr": 325, "verified": True},
    "omnihuman":   {"path": "/v1/ai/video/omni-human-1-5", "unit": "second", "cr": 30, "verified": True,
                    "note": "image_url + audio_url must be public URLs (use r2.py); 720p max 60 s, 1080p max 30 s audio"},
    "nano-banana-pro": {"path": "/v1/ai/text-to-image/nano-banana-pro", "unit": "image", "cr": 60, "verified": False},
    "seedream-5-edit": {"path": "/v1/ai/text-to-image/seedream-v5-pro-edit", "unit": "image", "cr": 40, "verified": False},
    "veed-fabric": {"path": "/v1/ai/lip-sync/veed-fabric-1-0", "unit": "second", "cr": 20, "verified": False},
    "latent-sync": {"path": "/v1/ai/lip-sync/latent-sync", "unit": "second", "cr": 20, "verified": False},
}
# Credit numbers are estimates for the approval card, not billing truth. Mystic/Kling come from past ledgers;
# OmniHuman is a placeholder until the first real task shows the actual charge. Update after each real run.


def dry_run():
    return os.environ.get("AI_AD_DRY_RUN") == "1" or "--dry-run" in sys.argv


def model(name):
    m = MODELS[name]
    if not m["verified"] and os.environ.get("AI_AD_ALLOW_UNVERIFIED") != "1":
        raise SystemExit(f"model {name} is not verified against the Magnific docs yet; use a verified model "
                         f"or set AI_AD_ALLOW_UNVERIFIED=1 after checking its API reference page")
    return m


def _headers():
    key = open(os.path.expanduser("~/.magnific_key")).read().strip()
    return {"x-magnific-api-key": key, "Content-Type": "application/json", "Accept": "application/json"}


def _err(e):
    body = e.read().decode(errors="replace")[:300] if hasattr(e, "read") else ""
    return f"{e} {body}".strip()


def ledger(workdir, line):
    p = os.path.join(workdir, "work", "analysis", "credits_ledger.txt")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + ("[DRY] " if dry_run() else "") + line.rstrip() + "\n")


VIDEO_UNITS = ("clip5s",)  # Kling-style AI video; may use the extra video allowance


def kind_of(name):
    return "video" if MODELS[name]["unit"] in VIDEO_UNITS else "base"


def provider_of(line):
    """Ledger lines carry provider=<name> (openart, higgsfield, heygen, openai); untagged lines are Magnific."""
    for tok in line.split():
        if tok.startswith("provider="):
            return tok[len("provider="):]
    return "magnific"


def spent(workdir, kind=None, provider="magnific"):
    """Sum of '~N cr' estimates for real (non-dry) tasks that were created.
    kind: None (all), 'base' or 'video'. provider: 'magnific' (default), 'openart', or None for all.
    Magnific and OpenArt credits are different currencies: never add them together for a cap."""
    p = os.path.join(workdir, "work", "analysis", "credits_ledger.txt")
    total = 0
    if os.path.exists(p):
        for ln in open(p):
            if "[DRY]" in ln or " created " not in ln:
                continue
            if kind and f"kind={kind}" not in ln:
                continue
            if provider and provider_of(ln) != provider:
                continue
            for tok in ln.split():
                if tok.startswith("~") and tok[1:].isdigit():
                    total += int(tok[1:])
    return total


def check_cap(workdir, cost, kind, cap=1000, video_extra=300):
    """Magnific budget. Base cap covers stills + lip-sync. AI video (Kling) may also use the extra allowance:
    hard total cap + video_extra. (OpenArt has its own cap: openart.check_cap.)"""
    base, video = spent(workdir, "base"), spent(workdir, "video")
    if kind == "base" and base + video + cost > cap:
        raise SystemExit(f"credit cap: stills/lip-sync would bring spend to ~{base + video + cost}, over the base cap {cap}. Ask the editor.")
    if kind == "video" and base + video + cost > cap + video_extra:
        raise SystemExit(f"credit cap: AI video would bring spend to ~{base + video + cost}, over {cap} + {video_extra} video allowance. Ask the editor.")


class NoCredits(Exception):
    """Magnific answered 402 / insufficient credits. Nothing was charged. The OpenArt fallback (AI video + AI speaker
    only) needs the editor's OK first, so scripts stop with exit code 3 instead of switching on their own."""


NO_CREDITS_EXIT = 3


def _is_no_credits(e, msg):
    return getattr(e, "code", None) == 402 or "insufficient credits" in msg.lower()


_CREATE_LOCK = threading.Lock()


def submit(workdir, name, body, label, est_cr, cap=1000, video_extra=300):
    """Create one task after the cap check. No retry. Returns task_id (or a mock id in dry run).
    Check + create + ledger run under one lock, so parallel workers can't both pass the cap check."""
    with _CREATE_LOCK:
        return _submit(workdir, name, body, label, est_cr, cap, video_extra)


def _submit(workdir, name, body, label, est_cr, cap, video_extra):
    m = model(name)
    kind = kind_of(name)
    if not dry_run():
        check_cap(workdir, est_cr, kind, cap, video_extra)
    if os.environ.get("MAGNIFIC_FORCE_402") == "1":  # test hook for the no-credits path; no network call
        ledger(workdir, f"{name} {label} NO_CREDITS (forced by MAGNIFIC_FORCE_402)")
        raise NoCredits(f"{label}: Magnific has no credits (forced)")
    if dry_run():
        tid = f"dry-{name}-{label}-{int(time.time() * 1000) % 100000}"
        ledger(workdir, f"{name} {label} task {tid} created ~{est_cr} cr est kind={kind}")
        return tid
    req = urllib.request.Request(API + m["path"], method="POST", headers=_headers(), data=json.dumps(body).encode())
    try:
        tid = json.load(urllib.request.urlopen(req, timeout=120))["data"]["task_id"]
    except Exception as e:  # noqa: BLE001 - log and stop, never retry a paid create
        msg = _err(e)
        if _is_no_credits(e, msg):
            ledger(workdir, f"{name} {label} NO_CREDITS {msg}")
            raise NoCredits(f"{label}: Magnific has no credits") from None
        ledger(workdir, f"{name} {label} create FAILED {msg}")
        raise
    ledger(workdir, f"{name} {label} task {tid} created ~{est_cr} cr est kind={kind}")
    return tid


def poll(workdir, name, tid, label, max_s=900):
    """Poll every 5 s up to max_s. Returns the list of result URLs. Raises on FAILED / timeout."""
    if dry_run():
        ledger(workdir, f"{name} {label} task {tid} COMPLETED")
        return [f"dry://{name}/{label}"]
    path = MODELS[name].get("poll_path", MODELS[name]["path"])
    end = time.time() + max_s
    while time.time() < end:
        time.sleep(5)
        try:
            st = json.load(urllib.request.urlopen(urllib.request.Request(f"{API}{path}/{tid}", headers=_headers()), timeout=60))["data"]
        except Exception as e:  # noqa: BLE001 - a failed status read is free; keep polling until the cap
            print(f"{label}: poll error {_err(e)}", file=sys.stderr)
            continue
        if st.get("status") == "COMPLETED":
            ledger(workdir, f"{name} {label} task {tid} COMPLETED")
            return st.get("generated") or []
        if st.get("status") == "FAILED":
            ledger(workdir, f"{name} {label} task {tid} FAILED")
            raise RuntimeError(f"{label}: task FAILED")
    ledger(workdir, f"{name} {label} task {tid} TIMED OUT after {max_s}s (may still finish; check before re-creating)")
    raise TimeoutError(f"{label}: timed out")


def download(url, out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if url.startswith("dry://"):
        placeholder(out)
        return out
    urllib.request.urlretrieve(url, out)
    return out


def placeholder(out, seconds=5, w=1080, h=1920):
    """Grey test media for dry runs, made with ffmpeg (or an empty file if ffmpeg is missing)."""
    ext = os.path.splitext(out)[1].lower()
    label = os.path.basename(out)
    if ext in (".png", ".jpg", ".jpeg"):
        args = ["-f", "lavfi", "-i", f"color=c=gray:s={w}x{h}", "-frames:v", "1"]
    elif ext in (".mp4", ".mov"):
        args = ["-f", "lavfi", "-i", f"color=c=gray:s={w}x{h}:r=30:d={seconds}", "-pix_fmt", "yuv420p"]
    elif ext in (".wav", ".mp3"):
        args = ["-f", "lavfi", "-i", f"sine=frequency=220:duration={seconds}"]
    else:
        open(out, "wb").close()
        return
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args, out], check=True)
    else:
        open(out, "wb").close()
    print(f"[dry] placeholder {label}")


def load_script(workdir):
    p = os.path.join(workdir, "work", "script", "script.json")
    if not os.path.exists(p):
        raise SystemExit("work/script/script.json not found; write it and run plan_ad.py first")
    return json.load(open(p))


# --- images: macOS sips when it's there (handles HEIC), else ffmpeg (Windows/Linux) ---

def img_convert(src, dst, max_px=None, jpeg_quality=88):
    """Convert src to dst's format (.png/.jpg), shrinking the long edge to max_px if given. Raises on failure."""
    jpeg = dst.lower().endswith((".jpg", ".jpeg"))
    if shutil.which("sips"):
        cmd = ["sips", "-s", "format", "jpeg" if jpeg else "png"]
        if jpeg:
            cmd += ["-s", "formatOptions", str(jpeg_quality)]
        if max_px:
            cmd += ["-Z", str(max_px)]
        subprocess.run(cmd + [src, "--out", dst], check=True, capture_output=True)
        return dst
    vf = f"scale='min(iw,{max_px})':'min(ih,{max_px})':force_original_aspect_ratio=decrease" if max_px else "null"
    q = ["-q:v", str(max(2, min(31, round((100 - jpeg_quality) / 4))))] if jpeg else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", vf, "-frames:v", "1", "-update", "1", *q, dst],
                   check=True, capture_output=True)
    return dst


def img_size(path):
    """(width, height) of an image."""
    if shutil.which("sips"):
        out = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", path], capture_output=True, text=True).stdout
        dims = [int(l.split()[-1]) for l in out.splitlines() if "pixel" in l]
    else:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                              "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
        dims = [int(x) for x in out.split(",")[:2]] if out else []
    if len(dims) != 2:
        raise RuntimeError(f"can't read the size of {path}")
    return dims[0], dims[1]


def img_crop_center(path, w, h):
    """Centre-crop an image in place to w x h."""
    if shutil.which("sips"):
        subprocess.run(["sips", "--cropToHeightWidth", str(h), str(w), path], check=True, capture_output=True)
        return
    tmp = path + ".crop" + os.path.splitext(path)[1]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", f"crop={w}:{h}", "-frames:v", "1", "-update", "1", tmp],
                   check=True, capture_output=True)
    os.replace(tmp, path)


def jpeg_b64(path, max_px=1536, max_bytes=8_000_000):
    """Image -> base64 JPEG (resized), for inputs that take base64."""
    import base64, tempfile
    fd, tmp = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    try:
        img_convert(path, tmp, max_px, 88)
        data = open(tmp, "rb").read()
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    if len(data) > max_bytes:
        raise SystemExit(f"{path}: JPEG still {len(data)} bytes; use a smaller max_px")
    return base64.b64encode(data).decode()


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def indices(args, default):
    """Line numbers given on the command line (bare integers), else `default`."""
    nums, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a.startswith("--"):
            skip = a in ("--cap", "--video-extra", "--voice", "--voices", "--mood", "--music-db",
                          "--provider", "--openart-cap", "--openart-model", "--resolution",
                          "--higgsfield-cap", "--higgsfield-model", "--heygen-cap", "--heygen-model",
                          "--openai-cap", "--openai-quality", "--openai-model", "--prompt")  # flags that take a value
        elif a.isdigit():
            nums.append(int(a))
    return nums or list(default)


def parallel(fn, items, workers=2):
    """Run fn over items, 2 at a time (Magnific limits concurrent tasks per model); print each result."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(fn, items))
    for r in results:
        print(r)
    return results


def workdir_arg():
    """First non-flag argv after the script = job workdir (defaults to cwd)."""
    rest = [a for a in sys.argv[1:] if not a.startswith("--")]
    return os.path.abspath(rest[0]) if rest else os.getcwd()
