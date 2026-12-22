"""Talking-influencer clips: OmniHuman 1.5 (Magnific) from an approved shot still + that line's voice. PAID. Get approval first.

usage: python3 lipsync.py <workdir> [n ...] [--resolution 720p|1080p] [--dry-run] [--cap N --video-extra N]
       [--provider magnific|heygen|higgsfield|openart] [--heygen-cap USD] [--heygen-model heygen-avatar-6-turbo|heygen-avatar-6]
       --provider heygen = HeyGen Avatar 6 (opt-in, editor-approved USD cap, no R2 needed; see heygen.py).
       --prompt "<text>" overrides the motion prompt (character reels default to CHARACTER_PROMPT).
       Magnific out of credits -> exit code 3 (see speaker_openart() for the OpenArt AI speaker status).
  default = every "talk" line. Needs work/images/shot_<n>.png (approved) and work/audio/vo_<n>.wav (from tts.py).
  -> work/motion/talk_<n>.mp4

OmniHuman takes only PUBLIC image_url / audio_url, so both files go to R2 (r2.py, 1 h presigned links) and are deleted
after the run. Talking lines must be <= 8 s (cheaper, safer than one long clip). 2 tasks in parallel, no retries.
Credit estimate: ~30 cr per started second (placeholder until the first real task shows the true price).
"""
import math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import magnific as M  # noqa: E402
import r2  # noqa: E402
import openart as OA  # noqa: E402
import higgsfield as HF  # noqa: E402
import heygen as HG  # noqa: E402

PROMPT = ("A friendly young creator talking to the camera in a selfie-style product video, natural lip movement, "
          "small natural head movement and light hand gestures, keeps holding the product steady, stable camera.")
CHARACTER_PROMPT = ("The animated character talks warmly straight to the camera, mouth moving in sync with the voice, "
                    "blinking, small gentle head and hand gestures, same character, same clothes, same background, "
                    "stable camera.")


def prompt_for(s):
    """--prompt "<text>" overrides; character reels default to CHARACTER_PROMPT, product ads to PROMPT."""
    a = sys.argv
    if "--prompt" in a:
        return a[a.index("--prompt") + 1]
    return CHARACTER_PROMPT if s.get("kind") == "character" else PROMPT


def run(wd, i, res, cap, vx, prompt=PROMPT):
    img = os.path.join(wd, "work", "images", f"shot_{i}.png")
    wav = os.path.join(wd, "work", "audio", f"vo_{i}.wav")
    out = os.path.join(wd, "work", "motion", f"talk_{i}.mp4")
    if os.path.exists(out):
        return f"talk_{i}: exists (delete it to remake)"
    for p in (img, wav):
        if not os.path.exists(p):
            return f"talk_{i}: missing {os.path.relpath(p, wd)}"
    secs = M.duration(wav) if not M.dry_run() else 4
    if secs > 8.05:
        return f"talk_{i}: voice is {secs:.1f}s; talking shots must be <= 8 s (split the line)"
    est = math.ceil(secs) * M.MODELS["omnihuman"]["cr"]
    try:
        # cap check before uploading anything; submit() checks again
        if not M.dry_run():
            M.check_cap(wd, est, "base", cap, vx)
        jpg = img
        if not M.dry_run():
            import base64
            jpg = os.path.join(wd, "work", "analysis", f"_talk_{i}.jpg")
            open(jpg, "wb").write(base64.b64decode(M.jpeg_b64(img, 1536)))
        body = {"image_url": r2.upload(wd, jpg), "audio_url": r2.upload(wd, wav), "prompt": prompt, "resolution": res}
        tid = M.submit(wd, "omnihuman", body, f"talk_{i}", est, cap, vx)
        M.download(M.poll(wd, "omnihuman", tid, f"talk_{i}", 1200)[0], out)
        return f"talk_{i}: ok -> work/motion/talk_{i}.mp4 ({secs:.1f}s, ~{est} cr est)"
    except M.NoCredits:
        raise
    except Exception as e:  # noqa: BLE001
        return f"talk_{i}: FAILED {e}"


def main():
    wd = M.workdir_arg()
    s = M.load_script(wd)
    a = sys.argv
    res = a[a.index("--resolution") + 1] if "--resolution" in a else "720p"
    cap = int(a[a.index("--cap") + 1]) if "--cap" in a else 1000
    vx = int(a[a.index("--video-extra") + 1]) if "--video-extra" in a else 300
    todo = M.indices(a[2:], [i for i, l in enumerate(s["lines"]) if l["shot"] == "talk"])
    os.makedirs(os.path.join(wd, "work", "motion"), exist_ok=True)
    provider = a[a.index("--provider") + 1] if "--provider" in a else "magnific"
    prompt = prompt_for(s)
    if provider == "openart":
        speaker_openart()
    if provider == "higgsfield":
        hf_cap = float(a[a.index("--higgsfield-cap") + 1]) if "--higgsfield-cap" in a else 0.0
        if hf_cap <= 0:
            raise SystemExit("--provider higgsfield needs --higgsfield-cap USD (the dollars the editor approved)")
        hf_prompt = prompt if ("--prompt" in a or s.get("kind") == "character") else HF.SPEAKER_PROMPT
        M.parallel(lambda i: speaker_higgsfield(wd, i, hf_cap, hf_prompt), todo)
        return
    if provider == "heygen":
        hg_cap = float(a[a.index("--heygen-cap") + 1]) if "--heygen-cap" in a else 0.0
        if hg_cap <= 0:
            raise SystemExit("--provider heygen needs --heygen-cap USD (the dollars the editor approved)")
        hg_model = a[a.index("--heygen-model") + 1] if "--heygen-model" in a else HG.MODEL
        hg_prompt = a[a.index("--prompt") + 1] if "--prompt" in a else None
        M.parallel(lambda i: speaker_heygen(wd, i, hg_cap, hg_model, hg_prompt), todo)
        return
    try:
        M.parallel(lambda i: run(wd, i, res, cap, vx, prompt), todo)
    except M.NoCredits as e:
        if HF.has_key() or HG.has_key() or OA.SPEAKER_MODEL:
            from gen_broll import no_credits_exit
            hg = []
            if HG.has_key():
                hg = [f"HeyGen Avatar 6 Turbo ~${HG.quote_cents(6) * len(todo) / 100:.2f} ({len(todo)} x ~6s, "
                      f"${HG.RATES[HG.MODEL]}/s): rerun python3 lipsync.py <workdir> --provider heygen --heygen-cap <approved USD>"]
            no_credits_exit(e, "lipsync.py", OA.SPEAKER_MODEL, len(todo), "the AI speaker (Higgsfield: EXPERIMENTAL)",
                            HF.SPEAKER_MODEL, 5, extra=hg)
        print(f"MAGNIFIC_NO_CREDITS: {e}. No OpenArt speaker model that lip-syncs to our own voice file is set up "
              f"(openart.SPEAKER_MODEL), so talking shots can't fall back to OpenArt yet. Options for the editor: "
              f"top up Magnific, or the credit-free local SadTalker route.", file=sys.stderr)
        sys.exit(M.NO_CREDITS_EXIT)
    finally:
        r2.cleanup(wd)
        for f in os.listdir(os.path.join(wd, "work", "analysis")):
            if f.startswith("_talk_") and f.endswith(".jpg"):
                os.remove(os.path.join(wd, "work", "analysis", f))


def speaker_higgsfield(wd, i, hf_cap, prompt=None):
    """EXPERIMENTAL: Seedance 2.0 reference-to-video with the shot still + this line's voice (higgsfield.speaker)."""
    img = os.path.join(wd, "work", "images", f"shot_{i}.png")
    wav = os.path.join(wd, "work", "audio", f"vo_{i}.wav")
    out = os.path.join(wd, "work", "motion", f"talk_{i}.mp4")
    if os.path.exists(out):
        return f"talk_{i}: exists (delete it to remake)"
    for p in (img, wav):
        if not os.path.exists(p):
            return f"talk_{i}: missing {os.path.relpath(p, wd)}"
    try:
        HF.speaker(wd, img, wav, out, f"talk_{i}", hf_cap, prompt=prompt)
        return f"talk_{i}: ok (Higgsfield Seedance, EXPERIMENTAL: check the lip sync) -> work/motion/talk_{i}.mp4"
    except Exception as e:  # noqa: BLE001
        return f"talk_{i}: FAILED (Higgsfield) {e}"


def speaker_heygen(wd, i, cap, model=HG.MODEL, prompt=None):
    """HeyGen Avatar 6 (opt-in): the shot still + this line's voice, uploaded to HeyGen (no R2)."""
    img = os.path.join(wd, "work", "images", f"shot_{i}.png")
    wav = os.path.join(wd, "work", "audio", f"vo_{i}.wav")
    out = os.path.join(wd, "work", "motion", f"talk_{i}.mp4")
    if os.path.exists(out):
        return f"talk_{i}: exists (delete it to remake)"
    for p in (img, wav):
        if not os.path.exists(p):
            return f"talk_{i}: missing {os.path.relpath(p, wd)}"
    secs = M.duration(wav) if not M.dry_run() else 4
    if secs > 8.05:
        return f"talk_{i}: voice is {secs:.1f}s; talking shots must be <= 8 s (split the line)"
    try:
        s = M.load_script(wd)
        l = s["lines"][i]
        wide = s.get("format", {}).get("aspect") == "16:9"
        HG.speaker(wd, img, wav, out, f"talk_{i}", cap, model, size=(1920, 1080) if wide else (1080, 1920),
                   prompt=prompt or l.get("motion_prompt"), expressiveness=l.get("motion_expressiveness", "less"))
        return f"talk_{i}: ok (HeyGen {model}) -> work/motion/talk_{i}.mp4 ({secs:.1f}s, ~${HG.quote_cents(secs, model) / 100:.2f})"
    except Exception as e:  # noqa: BLE001
        return f"talk_{i}: FAILED (HeyGen) {e}"


def speaker_openart():
    """OpenArt AI speaker. Needs a model that takes OUR ElevenLabs voice file (the script and voice must stay ours;
    native-audio generation in the model's own voice is not used). The `openart generate video` CLI 0.1.x has no
    audio input flag, so this stays off until `openart model form` shows such a model and the CLI can pass it."""
    if not OA.SPEAKER_MODEL:
        raise SystemExit("OpenArt AI speaker is not available yet: no OpenArt model/CLI flag that lip-syncs to our "
                         "voice file (see openart.SPEAKER_MODEL). Top up Magnific or use the local SadTalker route.")
    raise SystemExit(f"OpenArt speaker model {OA.SPEAKER_MODEL} is set but its call isn't wired yet; add it in lipsync.py")


if __name__ == "__main__":
    main()
