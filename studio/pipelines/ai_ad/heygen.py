"""HeyGen Avatar 6: an opt-in AI speaker. It lip-syncs an approved shot still to OUR voice file (vo_<n>.wav).

Rules (editor decision 2026-11-27):
- Opt-in only: lipsync.py --provider heygen --heygen-cap <approved USD>. OmniHuman (Magnific) stays the default.
- Ledger amounts are in US cents, tagged provider=heygen, a separate currency from the other providers.
- Key in ~/.heygen_key (one line, chmod 600), header X-Api-Key. Never printed.
- Creating a video costs money, so there are no automatic retries. Uploads (/v3/assets) and status reads are free.
- Files are uploaded to HeyGen itself, so no R2 bucket is needed.
- AI_AD_DRY_RUN=1 / --dry-run: no network calls, placeholder media.

Docs: https://developers.heygen.com/docs/quick-start, models/avatar-6 (v3 API, checked 2026-11-27; v2 generate is sunset).
Python 3 stdlib only.

usage (free):
  python3 heygen.py check              key works? (lists one avatar look)
  python3 heygen.py status <video_id>  status of a job (refreshes the signed video_url)
"""
import json, math, os, sys, time, urllib.error, urllib.request, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import magnific as M  # noqa: E402

API = "https://api.heygen.com"
# USD per second at 1080p, from the HeyGen API pricing page (platform.heygen.com, signed in), checked 2026-11-27.
RATES = {"heygen-avatar-6-turbo": 0.05, "heygen-avatar-6": 0.10}
MODEL = "heygen-avatar-6-turbo"  # default: half the price of standard Avatar 6

CONTENT_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".wav": "audio/wav",
                 ".mp3": "audio/mpeg"}


def has_key():
    return os.path.exists(os.path.expanduser("~/.heygen_key"))


def _key():
    p = os.path.expanduser("~/.heygen_key")
    if not os.path.exists(p):
        raise SystemExit("~/.heygen_key is missing: the editor saves the HeyGen API key there (one line, chmod 600). "
                         "Keys are made at https://platform.heygen.com/api-keys")
    k = open(p).read().strip()
    if not k or "\n" in k:
        raise SystemExit("~/.heygen_key must be one line holding only the API key")
    return k


def _open(req, timeout):
    try:
        return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HeyGen {req.get_method()} {req.full_url.replace(API, '')}: HTTP {e.code} "
                           f"{e.read().decode(errors='replace')[:300]}") from None


def _data(r):
    return r.get("data", r) if isinstance(r, dict) else r


def _req(method, path, body=None, timeout=120):
    h = {"X-Api-Key": _key(), "Accept": "application/json"}
    data = None
    if body is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    return _data(_open(urllib.request.Request(API + path, data=data, method=method, headers=h), timeout))


def upload(path):
    """Free: POST /v3/assets (multipart field `file`). Returns the asset_id. Assets don't expire."""
    if M.dry_run():
        return f"dry-{os.path.basename(path)}"
    ct = CONTENT_TYPES.get(os.path.splitext(path)[1].lower())
    if not ct:
        raise SystemExit(f"{path}: HeyGen uploads here take jpg/png/wav/mp3 only")
    boundary = uuid.uuid4().hex
    head = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{os.path.basename(path)}\"\r\n"
            f"Content-Type: {ct}\r\n\r\n").encode()
    body = head + open(path, "rb").read() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(API + "/v3/assets", data=body, method="POST",
                                 headers={"X-Api-Key": _key(), "Accept": "application/json",
                                          "Content-Type": f"multipart/form-data; boundary={boundary}"})
    for attempt in range(3):  # free call: a 429 may wait and try again
        try:
            r = _data(_open(req, 300))
            break
        except RuntimeError as e:
            if "HTTP 429" not in str(e) or attempt == 2:
                raise
            time.sleep(20)
    aid = r.get("asset_id") or r.get("id")
    if not aid:
        raise RuntimeError(f"HeyGen upload gave no asset_id: {json.dumps(r)[:300]}")
    return aid


def check_cap(workdir, cents, cap_usd):
    used = M.spent(workdir, provider="heygen")
    if used + cents > cap_usd * 100:
        raise SystemExit(f"HeyGen cap: this would bring HeyGen spend to ~${(used + cents) / 100:.2f}, over the "
                         f"approved ${cap_usd:.2f}. Ask the editor.")


def quote_cents(seconds, model=MODEL):
    return math.ceil(round(math.ceil(seconds) * RATES[model] * 100, 6))


# Keep this neutral: Avatar 6 adds whatever the prompt names. "holding the product" made it invent a bottle in the
# hands when the still had none (test 2026-11-27). Only describe what is already in the still.
SPEAKER_PROMPT = ("The person talks naturally to the camera, accurate lip movement, small natural head movement and "
                  "blinking, hands stay as they are in the image, nothing new appears, same face, clothes and "
                  "background, stable camera.")


def speaker(workdir, image, wav, out, label, cap_usd, model=MODEL, max_s=1200, size=(1080, 1920),
            prompt=None, expressiveness="less"):
    """Shot still + our voice -> lip-synced talking clip, 1080x1920 (size=(1920, 1080) for 16:9). Length follows the audio.
    prompt: a line's own motion_prompt (emotion/acting, max 1,200 chars), else SPEAKER_PROMPT.
    expressiveness: "default" or "less" (the only values Avatar 6 takes)."""
    secs = 4.0 if M.dry_run() else M.duration(wav)
    if model not in RATES:
        raise SystemExit(f"unknown HeyGen model {model}; use one of {', '.join(RATES)}")
    cents = quote_cents(secs, model)
    with M._CREATE_LOCK:
        if M.dry_run():
            M.ledger(workdir, f"heygen {model} {label} created ~{cents} cents est kind=lipsync provider=heygen")
            M.placeholder(out, secs)
            return out
        check_cap(workdir, cents, cap_usd)  # before uploading anything
        body = {"model": model,
                "reference_images": [{"type": "asset_id", "asset_id": upload(image)}],
                "audio": {"type": "asset_id", "asset_id": upload(wav)},
                "resolution": "1080p", "output_width": size[0], "output_height": size[1],
                "motion_prompt": (prompt or SPEAKER_PROMPT)[:1200], "motion_expressiveness": expressiveness}
        try:
            r = _req("POST", "/v3/models/avatars", body)
        except Exception as e:  # noqa: BLE001 - log and stop, never retry a paid create
            M.ledger(workdir, f"heygen {model} {label} submit FAILED {e}")
            if "HTTP 400" in str(e) and "credit" in str(e).lower():
                raise RuntimeError(f"{label}: HeyGen API credits are empty. Top up at https://platform.heygen.com, "
                                   f"then rerun.") from None
            raise
        vid = r.get("video_id", "?")
        M.ledger(workdir, f"heygen {model} {label} video {vid} created ~{cents} cents est kind=lipsync provider=heygen")
    end = time.time() + max_s
    while time.time() < end:
        time.sleep(5)
        try:
            st = _req("GET", f"/v3/models/videos/{vid}", timeout=60)
        except Exception as e:  # noqa: BLE001 - a status read is free; keep polling until the cap
            print(f"{label}: poll error {e}", file=sys.stderr)
            continue
        s = st.get("status")
        if s == "completed":
            url = st.get("video_url")
            if not url:
                raise RuntimeError(f"{label}: completed without a video_url: {json.dumps(st)[:300]}")
            M.download(url, out)
            M.ledger(workdir, f"heygen {model} {label} video {vid} COMPLETED {st.get('width')}x{st.get('height')} "
                              f"{st.get('duration')}s")
            return out
        if s in ("failed", "cancelled"):
            M.ledger(workdir, f"heygen {model} {label} video {vid} {s.upper()} {st.get('failure_code')}")
            raise RuntimeError(f"{label}: HeyGen {s}: {st.get('failure_code')} {st.get('failure_message')}")
    M.ledger(workdir, f"heygen {model} {label} video {vid} TIMED OUT after {max_s}s (may still finish: "
                      f"heygen.py status {vid}; check before re-creating)")
    raise TimeoutError(f"{label}: timed out")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        _req("GET", "/v3/avatars/looks?limit=1")
        print("key ok. Avatar 6 1080p rates: " + ", ".join(f"{m} ${r}/s" for m, r in RATES.items()))
    elif cmd == "status" and len(sys.argv) > 2:
        print(json.dumps(_req("GET", f"/v3/models/videos/{sys.argv[2]}"), indent=2))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
