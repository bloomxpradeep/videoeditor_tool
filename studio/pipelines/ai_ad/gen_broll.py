"""AI video B-roll: Kling 2.6 Pro image-to-video (Magnific) from approved shot stills. PAID (~325 cr per 5 s clip).

usage: python3 gen_broll.py <workdir> [n ...] [--dry-run] [--cap N --video-extra N]
       python3 gen_broll.py <workdir> [n ...] --provider higgsfield --higgsfield-cap USD [--higgsfield-model kling-3-std]
       python3 gen_broll.py <workdir> [n ...] --provider openart --openart-cap N [--openart-model kling-3-omni]
  default = lines with broll_mode "kling". Needs the approved work/images/shot_<n>.png. -> work/motion/broll_<n>.mp4

Magnific out of credits -> exit code 3 with Higgsfield (USD) and OpenArt (credits) quotes. A fallback runs only
when the editor approved that quote and the rerun passes --provider higgsfield|openart with its cap.

Budget: AI video may use the base cap headroom plus the +300 video allowance (hard total cap + video_extra, default 1300).
House rules: animate products/objects, not people (AI people "look fake"); camera nearly still (AE adds push-ins and
transitions); fixed negative prompt; no audio; 2 tasks in parallel; no retries.
Lines with broll_mode "input" use the editor's own footage from input/ instead (nothing to generate here).
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import magnific as M  # noqa: E402
import openart as OA  # noqa: E402
import higgsfield as HF  # noqa: E402

MODEL = "kling-2.6"
NEG = "text, letters, watermark, logo, morphing, extra fingers, distorted face, flicker"
MOTION = " Camera almost still, very slow subtle motion only; the product keeps its exact shape, colour and label."
CHARACTER_MOTION = (" Smooth gentle animation, camera nearly still or a slow push-in; the character keeps exactly the same "
                    "face, crown, jewellery, clothes and colours; no new characters, no text.")


def motion_text(s, l):
    if s.get("kind") == "character":
        return (l.get("motion_prompt") or l.get("broll_prompt") or "") + CHARACTER_MOTION
    return (l.get("broll_prompt") or "") + MOTION


def run(wd, s, i, cap, vx, provider="magnific", oa_cap=0, oa_model=OA.DEFAULT_BROLL, hf_cap=0.0, hf_model=HF.DEFAULT_BROLL):
    l = s["lines"][i]
    img = os.path.join(wd, "work", "images", f"shot_{i}.png")
    out = os.path.join(wd, "work", "motion", f"broll_{i}.mp4")
    if os.path.exists(out):
        return f"broll_{i}: exists (delete it to remake)"
    if not os.path.exists(img):
        return f"broll_{i}: missing work/images/shot_{i}.png (generate and approve the still first)"
    if l.get("with_influencer") and s.get("kind") != "character":
        print(f"broll_{i}: NOTE this shot has the influencer in it; AI motion of people tends to look fake", file=sys.stderr)
    if provider == "higgsfield":
        try:
            HF.broll(wd, hf_model, img, motion_text(s, l), out, f"broll_{i}", hf_cap, 5)
            bad = [] if M.dry_run() else OA.check_clip(out, 5)
            return f"broll_{i}: ok (Higgsfield {hf_model}) -> work/motion/broll_{i}.mp4" + (f"  CHECK: {'; '.join(bad)}" if bad else "")
        except Exception as e:  # noqa: BLE001
            return f"broll_{i}: FAILED (Higgsfield) {e}"
    if provider == "openart":
        prompt = motion_text(s, l) + " Avoid: " + NEG + "."
        try:
            OA.generate_video(wd, oa_model, prompt, img, out, f"broll_{i}", oa_cap, "video", 5)
            bad = [] if M.dry_run() else OA.check_clip(out, 5)
            return f"broll_{i}: ok (OpenArt {oa_model}) -> work/motion/broll_{i}.mp4" + (f"  CHECK: {'; '.join(bad)}" if bad else "")
        except Exception as e:  # noqa: BLE001
            return f"broll_{i}: FAILED (OpenArt) {e}"
    body = {"image": "<b64>" if M.dry_run() else M.jpeg_b64(img, 1536), "prompt": motion_text(s, l),
            "negative_prompt": NEG, "duration": "5", "cfg_scale": 0.5, "generate_audio": False,
            "aspect_ratio": "widescreen_16_9" if s.get("format", {}).get("aspect") == "16:9" else "social_story_9_16"}
    try:
        tid = M.submit(wd, MODEL, body, f"broll_{i}", M.MODELS[MODEL]["cr"], cap, vx)
        M.download(M.poll(wd, MODEL, tid, f"broll_{i}", 1200)[0], out)
        return f"broll_{i}: ok -> work/motion/broll_{i}.mp4"
    except M.NoCredits:
        raise
    except Exception as e:  # noqa: BLE001
        return f"broll_{i}: FAILED {e}"


def main():
    wd = M.workdir_arg()
    s = M.load_script(wd)
    a = sys.argv
    cap = int(a[a.index("--cap") + 1]) if "--cap" in a else 1000
    vx = int(a[a.index("--video-extra") + 1]) if "--video-extra" in a else 300
    todo = M.indices(a[2:], [i for i, l in enumerate(s["lines"]) if l.get("broll_mode") == "kling"])
    if not todo:
        print("no kling lines in the script")
        return
    provider = a[a.index("--provider") + 1] if "--provider" in a else "magnific"
    oa_cap = int(a[a.index("--openart-cap") + 1]) if "--openart-cap" in a else 0
    oa_model = a[a.index("--openart-model") + 1] if "--openart-model" in a else OA.DEFAULT_BROLL
    hf_cap = float(a[a.index("--higgsfield-cap") + 1]) if "--higgsfield-cap" in a else 0.0
    hf_model = a[a.index("--higgsfield-model") + 1] if "--higgsfield-model" in a else HF.DEFAULT_BROLL
    if provider == "openart" and oa_cap <= 0:
        raise SystemExit("--provider openart needs --openart-cap N (the OpenArt credits the editor approved)")
    if provider == "higgsfield" and hf_cap <= 0:
        raise SystemExit("--provider higgsfield needs --higgsfield-cap USD (the dollars the editor approved)")
    os.makedirs(os.path.join(wd, "work", "motion"), exist_ok=True)
    try:
        M.parallel(lambda i: run(wd, s, i, cap, vx, provider, oa_cap, oa_model, hf_cap, hf_model), todo)
    except M.NoCredits as e:
        left = [i for i in todo if not os.path.exists(os.path.join(wd, "work", "motion", f"broll_{i}.mp4"))]
        no_credits_exit(e, "gen_broll.py", oa_model, len(left), "video")


def no_credits_exit(e, script, oa_model, n, what, hf_model=HF.DEFAULT_BROLL, seconds=5, hf_flag_extra="", extra=()):
    """Magnific is empty: print the fallback quotes (Higgsfield first, then OpenArt) and stop (exit 3).
    Never switch on our own: another account's money needs the editor's OK."""
    opts = []
    if HF.has_key():
        try:
            c = HF.quote_cents(hf_model, seconds) * n
            opts.append(f"Higgsfield ~${c / 100:.2f} ({n} x {seconds}s, {hf_model}): rerun "
                        f"python3 {script} <workdir> --provider higgsfield --higgsfield-cap <approved USD>{hf_flag_extra}")
        except BaseException as qe:  # noqa: BLE001
            opts.append(f"Higgsfield: no quote ({qe})")
    opts.extend(extra)  # e.g. HeyGen for the AI speaker
    if oa_model:
        try:
            per = OA.quote(oa_model)
            opts.append(f"OpenArt ~{per * n} credits ({n} x {per}, {oa_model}): rerun "
                        f"python3 {script} <workdir> --provider openart --openart-cap <approved>")
        except BaseException as qe:  # noqa: BLE001 - CLI missing / not logged in still has to reach the editor
            opts.append(f"OpenArt: no quote ({qe})")
    print(f"MAGNIFIC_NO_CREDITS: {e}. Fallbacks for {what} (ask the editor first): " + " | ".join(opts), file=sys.stderr)
    sys.exit(M.NO_CREDITS_EXIT)


if __name__ == "__main__":
    main()
