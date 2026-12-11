"""OpenAI GPT Image: any still. Scenes, faces, product re-shoots from a reference, text/poster/CTA cards.

Rules (editor decision 2026-12-11):
- Uses an OpenAI API key (billed per image), never a ChatGPT login. Key in ~/.openai_key (one line, chmod 600),
  saved from Reel Studio's "Connect OpenAI" box or by hand. Never printed or logged.
- PAID: get the editor's approval (cost in $) first. Every paid call needs --openai-cap <approved USD>.
- One request per image, no automatic retries (each retry bills again). Free calls (check) may retry.
- Ledger lines are in US cents, tagged provider=openai, a separate currency from the other providers.
  The cap check uses an estimate; the ledger records the real cost from the response's token usage.
- AI_AD_DRY_RUN=1 / --dry-run: no network calls, grey placeholders, [DRY] ledger lines.

Docs: developers.openai.com/api/docs/guides/image-generation + api-reference/images (checked 2026-12-11).
- gpt-image-1 shut down 2026-10-23; models before gpt-image-2 are gone.
- Custom WxH (both divisible by 16, ratio 1:3..3:1, > 2560x1440 experimental) is documented for
  gpt-image-2 / 2.5-*; 2.6 is not named there yet, so 2.6 stays off until a real test.
- Edits take up to 16 reference images as JSON {"images": [{"image_url": "data:..."}]}.
- Response: data[].b64_json + usage tokens. Prices per 1M tokens: text in $5, image in $8, image out $30.
Python 3 stdlib only (+ macOS sips for crops).

usage:
  python3 openai_image.py check                                       free: key works? model available?
  python3 openai_image.py quote [--quality medium] [--n 4]            free: estimated $ per image
  python3 openai_image.py <workdir> gen  --prompt "..." --out work/images/x.png --openai-cap 1 [opts]
  python3 openai_image.py <workdir> edit --prompt "..." --ref a.png [--ref b.png ...] --out ... --openai-cap 1 [opts]
opts: --aspect 9:16|16:9|1:1|4:5 (default 9:16 -> 1080x1920), --quality low|medium|high|xhigh (default medium),
      --model gpt-image-2.5-sunburst, --transparent (PNG with alpha: stickers, text elements), --dry-run
Refs in edit: "image 1", "image 2"... in the prompt mean the --ref files in order. Pass the real product photo as a ref
and say "keep the label exactly" so GPT does not redraw it.
"""
import base64, json, math, os, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import magnific as M  # noqa: E402

API = "https://api.openai.com/v1"
KEY_FILE = os.path.expanduser("~/.openai_key")

# USD per 1M tokens (pricing page, checked 2026-12-11). Same for the 2.x line.
RATES = {"text_in": 5.00, "image_in": 8.00, "out": 30.00}
MODELS = {
    "gpt-image-2.5-sunburst": {"verified": True, "qualities": ("low", "medium", "high", "xhigh", "max")},
    "gpt-image-2.5-flare":    {"verified": True, "qualities": ("low", "medium", "high", "xhigh", "max")},
    "gpt-image-2":            {"verified": True, "qualities": ("low", "medium", "high")},
    # Newest, but the docs don't list custom sizes for it yet: enable after one real 1088x1920 test.
    "gpt-image-2.6-sunburst": {"verified": False, "qualities": ("low", "medium", "high")},
}
MODEL = "gpt-image-2.5-sunburst"

# Cap-check estimates in US cents per ~2 MP portrait image, kept on the high side. The ledger gets the real cost
# from usage; correct these after the first real runs.
EST_CENTS = {"low": 2, "medium": 6, "high": 15, "xhigh": 25, "max": 45}
EDIT_EXTRA_CENTS = 1  # per reference image (image input tokens)

# aspect -> (size asked from the API, final size after a centre crop). API sizes must be multiples of 16.
ASPECTS = {"9:16": ((1088, 1920), (1080, 1920)), "16:9": ((1920, 1088), (1920, 1080)),
           "1:1": ((1440, 1440), (1440, 1440)), "4:5": ((1088, 1360), (1080, 1350))}

_pending = 0  # cents reserved by requests in flight (parallel workers)
_LOCK = threading.Lock()


def has_key():
    return os.path.exists(KEY_FILE)


def _key():
    if not has_key():
        raise SystemExit("~/.openai_key is missing: the editor connects OpenAI in Reel Studio (sidebar, 'Connect "
                         "OpenAI') or saves the API key there (one line, chmod 600). Keys: platform.openai.com/api-keys")
    k = open(KEY_FILE).read().strip()
    if not k or "\n" in k:
        raise SystemExit("~/.openai_key must be one line holding only the API key")
    return k


def _req(method, path, body=None, timeout=300):
    h = {"Authorization": f"Bearer {_key()}", "Accept": "application/json"}
    data = None
    if body is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(API + path, data=data, method=method, headers=h),
                                                timeout=timeout))
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode(errors="replace")).get("error", {}).get("message", "")
        except Exception:  # noqa: BLE001
            msg = ""
        raise RuntimeError(f"OpenAI {method} {path}: HTTP {e.code} {msg[:400]}") from None


def model(name):
    if name not in MODELS:
        raise SystemExit(f"unknown OpenAI image model {name}; use one of {', '.join(MODELS)}")
    if not MODELS[name]["verified"] and os.environ.get("AI_AD_ALLOW_UNVERIFIED") != "1":
        raise SystemExit(f"{name} is not verified for custom 9:16 sizes yet; use {MODEL} "
                         "or set AI_AD_ALLOW_UNVERIFIED=1 for a test")
    return MODELS[name]


def est_cents(quality, refs=0):
    return EST_CENTS[quality] + EDIT_EXTRA_CENTS * refs


def real_cents(usage):
    """Cost from the response's usage block, rounded up to a cent."""
    if not usage:
        return None
    det = usage.get("input_tokens_details") or {}
    img_in = det.get("image_tokens", 0)
    txt_in = det.get("text_tokens", max(0, usage.get("input_tokens", 0) - img_in))
    usd = (txt_in * RATES["text_in"] + img_in * RATES["image_in"] + usage.get("output_tokens", 0) * RATES["out"]) / 1e6
    return math.ceil(round(usd * 100, 6))


def check_cap(workdir, cents, cap_usd):
    used = M.spent(workdir, provider="openai")
    if used + _pending + cents > cap_usd * 100:
        raise SystemExit(f"OpenAI cap: this would bring OpenAI spend to ~${(used + _pending + cents) / 100:.2f}, over "
                         f"the approved ${cap_usd:.2f}. Ask the editor.")


def _ref_url(path):
    """Reference image -> data URL. PNG under 10 MB goes as is (keeps alpha); anything else as a sips JPEG."""
    if path.lower().endswith(".png") and os.path.getsize(path) < 10_000_000:
        return "data:image/png;base64," + base64.b64encode(open(path, "rb").read()).decode()
    return "data:image/jpeg;base64," + M.jpeg_b64(path, max_px=2048)


def _crop(path, final):
    w, h = final
    subprocess.run(["sips", "--cropToHeightWidth", str(h), str(w), path], check=True, capture_output=True)


def _run(workdir, endpoint, body, out, label, cents, cap_usd, final):
    global _pending
    name = body["model"]
    tag = f"openai {name} {label}"
    with _LOCK:
        if M.dry_run():
            M.ledger(workdir, f"{tag} created ~{cents} cents est kind=image provider=openai")
            os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
            M.placeholder(out, w=final[0], h=final[1])
            return out
        check_cap(workdir, cents, cap_usd)
        _pending += cents
    try:
        t0 = time.time()
        try:
            r = _req("POST", endpoint, body, timeout=600)
        except RuntimeError as e:  # HTTP error: OpenAI did not make an image. Never retry a paid create.
            M.ledger(workdir, f"{tag} create FAILED {e}")
            low = str(e).lower()
            if "no credits" in low or "insufficient_quota" in low or "exceeded your current quota" in low:
                raise RuntimeError(f"{label}: OPENAI_NO_CREDITS: the OpenAI API account has no credits (nothing was "
                                   "charged). Add credit at platform.openai.com/settings/organization/billing "
                                   "(ChatGPT Plus does not cover the API), then rerun.") from None
            if "HTTP 400" in str(e) and ("safety" in str(e).lower() or "moderation" in str(e).lower()):
                raise RuntimeError(f"{label}: OpenAI refused the prompt (content policy). Reword it; "
                                   f"don't resend the same prompt. {e}") from None
            raise
        except Exception as e:  # noqa: BLE001 - lost connection: it may have been billed, so count the estimate
            M.ledger(workdir, f"{tag} created ~{cents} cents est (response lost, may be billed: {e}) "
                              f"kind=image provider=openai")
            raise
        c = real_cents(r.get("usage")) or cents
        M.ledger(workdir, f"{tag} created ~{c} cents kind=image provider=openai "
                          f"size={r.get('size', body.get('size'))} quality={r.get('quality', body.get('quality'))} "
                          f"{time.time() - t0:.0f}s")
    finally:
        with _LOCK:
            _pending -= cents
    b64 = (r.get("data") or [{}])[0].get("b64_json")
    if not b64:
        raise RuntimeError(f"{label}: OpenAI answered without an image: {json.dumps(r)[:300]}")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    tmp = out + ".part.png"
    with open(tmp, "wb") as f:
        f.write(base64.b64decode(b64))
    if body["size"] != f"{final[0]}x{final[1]}":
        _crop(tmp, final)
    if not out.lower().endswith(".png"):  # e.g. .jpg wanted
        subprocess.run(["sips", "-s", "format", "jpeg", tmp, "--out", out], check=True, capture_output=True)
        os.remove(tmp)
    else:
        os.replace(tmp, out)
    return out


def _body(prompt, aspect, quality, model_name, transparent):
    m = model(model_name)
    if quality not in m["qualities"]:
        raise SystemExit(f"{model_name} takes quality {', '.join(m['qualities'])}")
    if aspect not in ASPECTS:
        raise SystemExit(f"aspect must be one of {', '.join(ASPECTS)}")
    req, final = ASPECTS[aspect]
    body = {"model": model_name, "prompt": prompt, "size": f"{req[0]}x{req[1]}", "quality": quality,
            "n": 1, "output_format": "png"}
    if transparent:
        body["background"] = "transparent"
    return body, final


def generate(workdir, prompt, out, label, cap_usd, aspect="9:16", quality="medium", model_name=MODEL,
             transparent=False):
    """Text -> image. Returns the output path."""
    body, final = _body(prompt, aspect, quality, model_name, transparent)
    return _run(workdir, "/images/generations", body, out, label, est_cents(quality), cap_usd,
                final)


def edit(workdir, prompt, refs, out, label, cap_usd, aspect="9:16", quality="medium", model_name=MODEL,
         transparent=False):
    """Reference image(s) + prompt -> image. refs: up to 16 paths, 'image 1' = refs[0]. Returns the output path."""
    if not refs or len(refs) > 16:
        raise SystemExit("edit needs 1 to 16 --ref images")
    for p in refs:
        if not os.path.exists(p):
            raise SystemExit(f"reference not found: {p}")
    body, final = _body(prompt, aspect, quality, model_name, transparent)
    body["images"] = [{"image_url": "<ref>"} for _ in refs] if M.dry_run() else [{"image_url": _ref_url(p)} for p in refs]
    return _run(workdir, "/images/edits", body, out, label, est_cents(quality, len(refs)), cap_usd,
                final)


def check():
    for attempt in range(3):  # free call
        try:
            _req("GET", f"/models/{MODEL}", timeout=30)
            break
        except RuntimeError as e:
            if "HTTP 429" not in str(e) or attempt == 2:
                raise SystemExit(f"OpenAI check failed: {e}")
            time.sleep(10)
    print(f"key ok, {MODEL} available. Estimates per 9:16 image: "
          + ", ".join(f"{q} ~${c / 100:.2f}" for q, c in EST_CENTS.items()))


def _flag(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args or args[0] == "check":
        return check()
    if args[0] == "quote":
        q, n = _flag("--quality", "medium"), int(_flag("--n", "1"))
        return print(f"~${est_cents(q) * n / 100:.2f} for {n} image(s) at {q} (estimate; the ledger records the real cost)")
    if len(args) < 2 or args[1] not in ("gen", "edit"):
        raise SystemExit(__doc__)
    wd, mode = os.path.abspath(args[0]), args[1]
    prompt, out, cap = _flag("--prompt"), _flag("--out"), _flag("--openai-cap")
    if not prompt or not out:
        raise SystemExit("--prompt and --out are required")
    if cap is None and not M.dry_run():
        raise SystemExit("--openai-cap <approved USD> is required: get the editor's OK on the $ estimate first "
                         "(openai_image.py quote)")
    out = out if os.path.isabs(out) else os.path.join(wd, out)
    if os.path.exists(out):
        return print(f"{os.path.basename(out)}: exists (delete it to remake)")
    refs = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--ref" and i + 1 < len(sys.argv)]
    refs = [p if os.path.isabs(p) else os.path.join(wd, p) for p in refs]
    kw = dict(aspect=_flag("--aspect", "9:16"), quality=_flag("--quality", "medium"),
              model_name=_flag("--model", MODEL), transparent="--transparent" in sys.argv)
    label = os.path.splitext(os.path.basename(out))[0]
    capf = float(cap or 0)
    try:
        if mode == "gen":
            p = generate(wd, prompt, out, label, capf, **kw)
        else:
            p = edit(wd, prompt, refs, out, label, capf, **kw)
    except (RuntimeError, TimeoutError) as e:
        raise SystemExit(f"{label}: FAILED {e}" if not str(e).startswith(label) else f"FAILED {e}")
    print(f"{label}: ok -> {os.path.relpath(p, wd)}")


if __name__ == "__main__":
    main()
