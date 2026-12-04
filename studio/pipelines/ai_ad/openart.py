"""OpenArt CLI wrapper: the fallback for AI video (B-roll clips) and the AI speaker when Magnific has no credits.

Rules (editor decision 2026-11-25, see studio/skills/ai-product-ad/SKILL.md):
- Use OpenArt ONLY for AI video + AI speaker, ONLY after Magnific says "no credits" (magnific.NoCredits, exit 3),
  and ONLY with an editor-approved OpenArt credit cap (--openart-cap N). Stills never come from here.
- The CLI (~/.local/bin/openart) holds the login itself in ~/.openart/cli-credentials.json (OAuth, `openart login`).
  This module never reads or prints that file.
- A generate call costs credits: no automatic retries. `model list/form/cost`, `account`, `--dry-run` are free.
- Every task goes into work/analysis/credits_ledger.txt tagged provider=openart. OpenArt credits are their own
  currency: their cap is separate from the Magnific cap.
- AI_AD_DRY_RUN=1 / --dry-run: the CLI's own --dry-run prints the request; a placeholder clip is written.

Python 3 stdlib only.

usage (free checks):
  python3 openart.py status              login + balance
  python3 openart.py models              video models with image2video support
  python3 openart.py quote <model-id>    credits for one image2video clip
"""
import glob, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import magnific as M  # noqa: E402

# Model ids come from `openart model list`; "verified" = params checked with `openart model form <id> image2video`.
# Unverified models are blocked (same rule as magnific.model). Credits are read live with quote(); "cr" is only the
# fallback number for the plan_ad.py estimate.
MODELS = {
    # AI video B-roll (product shots, camera almost still). Checked 2026-11-25 with `openart model form/cost` (CLI 0.1.1).
    # Kling image2video has no aspectRatio field: the clip follows the start frame (our 9:16 still).
    # resolution std|pro|4k; duration 3-15; generateSound defaults on (the CLI can't turn it off; we drop the track).
    "kling-3-omni": {"unit": "clip5s", "cr": 175, "verified": True, "resolution": "std", "aspect": None},
    # Seedance 2.0 Mini: aspectRatio incl. 9:16, resolution 480p|720p, duration 4-15. Quote 200 cr (5 s 720p, with audio).
    "byte-plus-seedance-2-mini": {"unit": "clip5s", "cr": 200, "verified": True, "resolution": "720p", "aspect": "9:16"},
}
DEFAULT_BROLL = "kling-3-omni"
# AI speaker: needs a model that takes OUR voice file (ElevenLabs Hinglish) and lip-syncs to it. Checked 2026-11-25:
# no OpenArt model has an audio INPUT (Wan 3.0 "audio" / others' generateSound|generateAudio are on/off switches for
# the model's own sound), and the local SadTalker only animates a still. So this stays None.
SPEAKER_MODEL = None

TIMEOUT_S = 900


def cli():
    exe = shutil.which("openart") or os.path.expanduser("~/.local/bin/openart")
    if not os.path.exists(exe):
        raise SystemExit("openart CLI not installed. Run scripts/setup-studio-mac.sh (OpenArt step) or see "
                         "https://github.com/OpenArt-AI/cli, then `openart login`.")
    if not os.path.exists(os.path.expanduser("~/.openart/cli-credentials.json")) and not os.environ.get("OPENART_TOKEN"):
        raise SystemExit("OpenArt is not logged in. The editor runs `openart login` once (browser sign-in).")
    return exe


def _run(args, timeout=120, check=True):
    r = subprocess.run([cli(), *args, "--no-input", "--quiet"], capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"openart {' '.join(args[:2])}: {(r.stderr or r.stdout).strip()[:400]}")
    return r


def _json(args, timeout=120):
    out = _run([*args, "--json"], timeout).stdout
    try:
        return json.loads(out)
    except ValueError:
        raise RuntimeError(f"openart {' '.join(args[:2])}: expected JSON, got {out[:200]!r}") from None


def model(name):
    m = MODELS.get(name)
    if m is None:
        raise SystemExit(f"OpenArt model {name} is not in openart.MODELS; add it after `openart model form {name} image2video`")
    if not m["verified"] and os.environ.get("AI_AD_ALLOW_UNVERIFIED") != "1":
        raise SystemExit(f"OpenArt model {name} is not verified yet: check `openart model form {name} image2video`, "
                         f"then set verified True in openart.MODELS")
    return m


def balance():
    """Free. Returns the account JSON (plan, credits)."""
    return _json(["account"])


def quote(name, mode="image2video"):
    """Free: credits for one generation of `name` in `mode` (`openart model cost` never spends)."""
    if M.dry_run() and not os.path.exists(os.path.expanduser("~/.openart/cli-credentials.json")):
        return MODELS.get(name, {}).get("cr") or 0
    data = _json(["model", "cost", "--model", name, "--mode", mode])
    items = data.get("items") if isinstance(data, dict) else data
    for it in items or []:
        if it.get("model") in (name, None) or len(items) == 1:
            for k in ("totalCredits", "credits", "cost"):
                if isinstance(it.get(k), (int, float)):
                    return int(round(it[k]))
    raise RuntimeError(f"no credit quote for {name} {mode}: {json.dumps(data)[:300]}")


def check_cap(workdir, cost, cap):
    used = M.spent(workdir, provider="openart")
    if used + cost > cap:
        raise SystemExit(f"OpenArt cap: this would bring OpenArt spend to ~{used + cost}, over the approved {cap}. Ask the editor.")


def generate_video(workdir, name, prompt, image, out, label, cap, kind="video", duration=5, resolution="720p"):
    """One image-to-video generation, downloaded to `out`. No retry. Returns `out`."""
    model(name)
    with M._CREATE_LOCK:  # cap check + create + ledger together, like magnific.submit
        est = quote(name)
        if not M.dry_run():
            check_cap(workdir, est, cap)
        tmp = tempfile.mkdtemp(prefix=f"openart_{label}_", dir=os.path.join(workdir, "work", "analysis"))
        m = MODELS[name]
        args = ["generate", "video", prompt, "--model", name, "--image", image, "--duration", str(duration),
                "--resolution", m.get("resolution") or resolution, "-o", tmp + "/", "--timeout", f"{TIMEOUT_S}s"]
        if m.get("aspect"):
            args += ["--aspect-ratio", m["aspect"]]
        if M.dry_run():
            r = _run([*args, "--dry-run"], 60, check=False)
            M.ledger(workdir, f"openart {name} {label} created ~{est} cr est kind={kind} provider=openart (dry-run exit {r.returncode})")
            print((r.stdout or r.stderr).strip()[:600], file=sys.stderr)
            shutil.rmtree(tmp, ignore_errors=True)
            M.placeholder(out, duration)
            return out
        M.ledger(workdir, f"openart {name} {label} submitting ~{est} cr est kind={kind} provider=openart")
        try:
            r = _run([*args, "--json"], TIMEOUT_S + 120, check=False)
        except subprocess.TimeoutExpired:
            M.ledger(workdir, f"openart {name} {label} created ~{est} cr est kind={kind} provider=openart TIMED OUT "
                              f"(may still finish: `openart creation list --type video`; check before re-creating)")
            raise
    gid = _gen_id(r.stdout)
    if r.returncode != 0:
        # The CLI may have submitted before failing (e.g. a wait timeout), so count it as spent unless we know it didn't.
        M.ledger(workdir, f"openart {name} {label} created? ~{est} cr est kind={kind} provider=openart id={gid} "
                          f"FAILED {(r.stderr or r.stdout).strip()[:300]}")
        raise RuntimeError(f"{label}: openart generate failed: {(r.stderr or r.stdout).strip()[:300]}")
    M.ledger(workdir, f"openart {name} {label} created ~{est} cr est kind={kind} provider=openart id={gid} COMPLETED")
    got = sorted(glob.glob(os.path.join(tmp, "**", "*.mp4"), recursive=True))
    if not got:
        raise RuntimeError(f"{label}: generation finished but no .mp4 was downloaded to {tmp}")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    # Drop the model's own generated sound: the ad's audio is our voice + BGM mix.
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", got[0], "-an", "-c:v", "copy", out], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def _gen_id(stdout):
    try:
        d = json.loads(stdout)
    except ValueError:
        return "?"
    for k in ("id", "historyId", "history_id", "generationId"):
        if isinstance(d, dict) and d.get(k):
            return str(d[k])
    return "?"


def upload(workdir, path):
    """Upload a reference file (e.g. a voice wav for an audio-driven speaker model). Returns its cdn.openart.ai URL."""
    if M.dry_run():
        return f"dry://openart/{os.path.basename(path)}"
    d = _json(["upload", "add", path])
    for k in ("url", "cdnUrl"):
        if d.get(k):
            return d[k]
    raise RuntimeError(f"upload {path}: no url in {json.dumps(d)[:200]}")


def check_clip(path, want_s, tol=0.35):
    """ffprobe check: portrait 9:16-ish and the expected length."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
    w, h = (int(x) for x in out.split(",")[:2])
    d = M.duration(path)
    problems = []
    if abs(w / h - 9 / 16) > 0.02:
        problems.append(f"{w}x{h} is not 9:16")
    if want_s and abs(d - want_s) > tol:
        problems.append(f"{d:.2f}s, expected ~{want_s}s")
    return problems


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        a = balance()
        print(json.dumps({k: a.get(k) for k in ("plan", "credits", "credit", "balance") if k in a} or a, indent=1)[:800])
    elif cmd == "models":
        print(_run(["model", "list", "--type", "video"], check=False).stdout or _run(["model", "list"]).stdout)
    elif cmd == "quote":
        print(quote(sys.argv[2]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
