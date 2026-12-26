"""Higgsfield API: the first fallback for AI video (B-roll) and the AI speaker when Magnific has no credits.

Rules (editor decision 2026-11-25, see studio/skills/ai-product-ad/SKILL.md):
- AI video + AI speaker only. Stills never come from here.
- Runs only with an editor-approved USD cap (--higgsfield-cap 2.00). Ledger amounts are in US cents
  (tagged provider=higgsfield), a separate currency from Magnific and OpenArt credits.
- Key in ~/.higgsfield_key as one line KEY_ID:KEY_SECRET (header `Authorization: Key ID:SECRET`). Never printed.
- A submit costs money: no automatic retries (an Idempotency-Key guards against double submits). Polling,
  uploads and /estimate are free. Failed / nsfw results are not charged.
- AI_AD_DRY_RUN=1 / --dry-run: no network calls, placeholder media.

Docs: https://docs.higgsfield.ai/docs/llms.txt (checked 2026-11-25). Python 3 stdlib only.

usage (free):
  python3 higgsfield.py check             key works? (free estimate call)
  python3 higgsfield.py quote <model> [s] price for an s-second clip (default 5)
"""
import json, math, os, re, sys, time, urllib.error, urllib.request, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import magnific as M  # noqa: E402

API = "https://api.higgsfield.ai"

# path = submit endpoint; res = the resolution we ask for (its USD/s comes from /estimate).
# Kling 3.0 std image-to-video: image_url, prompt, duration 3-15, sound on|off, cfg_scale; framing follows the image.
# Seedance 2.0 image-to-video: image_url, prompt, duration 4-15, resolution, generate_audio; framing follows the image.
# Seedance 2.0 reference-to-video: image_urls, audio_urls (2-15 s each, <= 15 s total), prompt, duration 4-15,
#   resolution, aspect_ratio 9:16, generate_audio. EXPERIMENTAL as the AI speaker: the docs don't say the audio
#   drives lip movement; the 2026-11-25 test decides (see memory no-kling-video-api).
MODELS = {
    "kling-3-std": {"path": "kling-video/v3.0/std/image-to-video", "res": "720p", "kind": "video"},
    "seedance-2": {"path": "bytedance/seedance-2.0/image-to-video", "res": "720p", "kind": "video"},
    "seedance-2-speaker": {"path": "bytedance/seedance-2.0/reference-to-video", "res": "720p", "kind": "lipsync"},
}
DEFAULT_BROLL = "kling-3-std"
SPEAKER_MODEL = "seedance-2-speaker"
NEG = "text, letters, watermark, logo, morphing, extra fingers, distorted face, flicker"


def has_key():
    return os.path.exists(os.path.expanduser("~/.higgsfield_key"))


def _key():
    p = os.path.expanduser("~/.higgsfield_key")
    if not os.path.exists(p):
        raise SystemExit("~/.higgsfield_key is missing: the editor saves KEY_ID:KEY_SECRET there (one line, chmod 600)")
    k = open(p).read().strip()
    if k.count(":") != 1:
        raise SystemExit("~/.higgsfield_key must be one line KEY_ID:KEY_SECRET (exactly one colon)")
    return k


def _req(method, url, body=None, headers=None, timeout=120):
    h = {"Authorization": "Key " + _key(), "Accept": "application/json", **(headers or {})}
    data = None
    if body is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(url, data=data, method=method, headers=h), timeout=timeout))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Higgsfield {method} {url.replace(API, '')}: HTTP {e.code} {e.read().decode(errors='replace')[:300]}") from None


def usd_per_s(name, with_video_input=False):
    """Free: /estimate gives a pricing description; pick the USD/s for our resolution."""
    m = MODELS[name]
    body = {"image_url": "https://example.com/x.jpg", "prompt": "x", "duration": 5}
    if name == "seedance-2-speaker":
        body = {"image_urls": ["https://example.com/x.jpg"], "prompt": "x", "duration": 5}
    desc = _req("POST", f"{API}/estimate/{m['path']}", body).get("pricing_description", "")
    if "With video input" in desc and not with_video_input:
        desc = desc.split("With video input")[0]
    hit = re.search(re.escape(m["res"]) + r":\s*\$([0-9]+(?:\.[0-9]+)?)", desc)
    if not hit:  # 2026-12 wording: "... at 720p: audio off (sound=off): $0.0714; audio on ...": first price after the res
        hit = re.search(re.escape(m["res"]) + r"[^$]{0,80}?\$([0-9]+(?:\.[0-9]+)?)", desc)
    if not hit:
        raise RuntimeError(f"no {m['res']} rate in the Higgsfield estimate for {name}: {desc[:200]}")
    return float(hit.group(1))


def quote_cents(name, seconds):
    if M.dry_run() and not has_key():
        return 0
    return math.ceil(usd_per_s(name) * seconds * 100)


def check_cap(workdir, cents, cap_usd):
    used = M.spent(workdir, provider="higgsfield")
    if used + cents > cap_usd * 100:
        raise SystemExit(f"Higgsfield cap: this would bring Higgsfield spend to ~${(used + cents) / 100:.2f}, over the "
                         f"approved ${cap_usd:.2f}. Ask the editor.")


CONTENT_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".wav": "audio/wav"}


def upload(path):
    """Free: Higgsfield's own upload (presigned PUT, 1 h). Returns the public_url to pass as image_url/audio_url."""
    if M.dry_run():
        return f"dry://higgsfield/{os.path.basename(path)}"
    ct = CONTENT_TYPES.get(os.path.splitext(path)[1].lower())
    if not ct:
        raise SystemExit(f"{path}: Higgsfield uploads take jpg/png/webp/wav only")
    u = _req("POST", f"{API}/files/generate-upload-url", {"content_type": ct})
    put = urllib.request.Request(u["upload_url"], data=open(path, "rb").read(), method="PUT",
                                 headers=u.get("upload_headers") or {"Content-Type": ct})  # no API credentials here
    urllib.request.urlopen(put, timeout=300).read()
    return u["public_url"]


def generate(workdir, name, body, label, cents, cap_usd, out, max_s=1200):
    """Submit once (no retry), poll every 5 s up to max_s, download the video to `out`."""
    m = MODELS[name]
    kind = m["kind"]
    with M._CREATE_LOCK:
        if M.dry_run():
            M.ledger(workdir, f"higgsfield {name} {label} created ~{cents} cents est kind={kind} provider=higgsfield")
            M.placeholder(out, body.get("duration", 5))
            return out
        check_cap(workdir, cents, cap_usd)
        try:
            r = _req("POST", f"{API}/{m['path']}", body, {"Idempotency-Key": str(uuid.uuid4())})
        except Exception as e:  # noqa: BLE001 - log and stop, never retry a paid submit
            if "not_enough_credits" in str(e):
                M.ledger(workdir, f"higgsfield {name} {label} NO_CREDITS (not charged)")
                raise RuntimeError(f"{label}: the Higgsfield API balance is empty (403 not_enough_credits). "
                                   f"Add funds at https://console.higgsfield.ai (API balance), then rerun.") from None
            M.ledger(workdir, f"higgsfield {name} {label} submit FAILED {e}")
            raise
        rid = r.get("request_id", "?")
        M.ledger(workdir, f"higgsfield {name} {label} request {rid} created ~{cents} cents est kind={kind} provider=higgsfield")
    status_url = r.get("status_url") or f"{API}/requests/{rid}/status"
    end = time.time() + max_s
    while time.time() < end:
        time.sleep(5)
        try:
            st = _req("GET", status_url, timeout=60)
        except Exception as e:  # noqa: BLE001 - a status read is free; keep polling until the cap
            print(f"{label}: poll error {e}", file=sys.stderr)
            continue
        s = st.get("status")
        if s == "completed":
            url = (st.get("video") or {}).get("url")
            if not url:
                raise RuntimeError(f"{label}: completed without a video url: {json.dumps(st)[:300]}")
            os.makedirs(os.path.dirname(out), exist_ok=True)
            urllib.request.urlretrieve(url, out)
            M.ledger(workdir, f"higgsfield {name} {label} request {rid} COMPLETED")
            return out
        if s in ("failed", "nsfw", "canceled"):
            M.ledger(workdir, f"higgsfield {name} {label} request {rid} {s.upper()} (not charged)")
            raise RuntimeError(f"{label}: Higgsfield request {s}: {json.dumps(st)[:300]}")
    M.ledger(workdir, f"higgsfield {name} {label} request {rid} TIMED OUT after {max_s}s (may still finish: "
                      f"GET {status_url}; check before re-creating)")
    raise TimeoutError(f"{label}: timed out")


def broll(workdir, name, image, prompt, out, label, cap_usd, seconds=5):
    """AI video B-roll from an approved still. No sound (the ad's audio is our mix)."""
    cents = quote_cents(name, seconds)
    url = upload(image)
    p = f"{prompt} Avoid: {NEG}."
    if name == "kling-3-std":
        body = {"image_url": url, "prompt": p, "duration": seconds, "sound": "off", "cfg_scale": 0.5}
    else:
        body = {"image_url": url, "prompt": p, "duration": seconds, "resolution": MODELS[name]["res"], "generate_audio": False}
    return generate(workdir, name, body, label, cents, cap_usd, out)


SPEAKER_PROMPT = ("The person in the image talks straight to the camera, speaking exactly the words in the reference "
                  "audio with accurate lip sync, natural small head movement and blinking, friendly expression, "
                  "stable camera, same face, same clothes, same background.")


def speaker(workdir, image, wav, out, label, cap_usd, generate_audio=True, prompt=None):
    """EXPERIMENTAL AI speaker: presenter still + our voice -> talking clip (Seedance 2.0 reference-to-video).
    Reference audio must be 2-15 s. Duration = audio rounded up (min 4 s); trim to the voice when assembling."""
    secs = 4.0 if M.dry_run() else M.duration(wav)
    if not 2 <= secs <= 15:
        raise SystemExit(f"{label}: voice is {secs:.1f}s; Seedance reference audio must be 2-15 s")
    seconds = max(4, math.ceil(secs))
    cents = quote_cents(SPEAKER_MODEL, seconds)
    body = {"image_urls": [upload(image)], "audio_urls": [upload(wav)], "prompt": prompt or SPEAKER_PROMPT, "duration": seconds,
            "resolution": MODELS[SPEAKER_MODEL]["res"], "aspect_ratio": "9:16", "generate_audio": generate_audio}
    return generate(workdir, SPEAKER_MODEL, body, label, cents, cap_usd, out)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        print(f"key ok: kling-3-std 720p ${usd_per_s('kling-3-std')}/s, seedance-2 720p ${usd_per_s('seedance-2')}/s")
    elif cmd == "quote":
        s = int(sys.argv[3]) if len(sys.argv) > 3 else 5
        print(f"{sys.argv[2]} {s}s: ~${quote_cents(sys.argv[2], s) / 100:.2f}")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
