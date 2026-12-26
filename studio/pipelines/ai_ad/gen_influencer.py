"""AI influencer stills: one character sheet, then one 9:16 still per script line. PAID (Magnific). Get approval first.

usage:
  python3 gen_influencer.py <workdir> sheet               -> work/images/influencer_sheet.png   (Mystic realism, ~50 cr)
  python3 gen_influencer.py <workdir> shots [n ...]       -> work/images/shot_<n>.png            (FLUX.2 Klein, ~40 cr each)
      no numbers = every line except broll_mode "input". Existing shot files are skipped (delete one to remake it).
  add --dry-run for placeholders, --cap N / --video-extra N to change the budget.
  --provider openai --openai-cap <approved USD> [--openai-quality medium] [--openai-model ...]: GPT Image instead of
      Magnific for the sheet (generate) and the shots (edit with the same references). ~$0.06/image at medium.

Persona comes from script.json "persona": a FICTIONAL person (age, look, setting). Never a real person or creator.
Character reels ("kind": "character"): the sheet comes from "character" + "style" (Mystic, with
work/images/style_ref.png as style_reference when present), and each shot uses only the sheet as reference with the
line's "still_prompt". No product photo.
Consistency: every shot passes the character sheet (input_image) and the best product photo (input_image_2) as references.
Lines with "with_influencer": false (or B-roll lines without it) get only the product photo.
No automatic retries: a failed shot is reported; re-run it by number only after the editor agrees.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import magnific as M  # noqa: E402
import openai_image as O  # noqa: E402

STYLE = ("Photorealistic vertical 9:16 smartphone-creator ad photo, natural skin texture, soft flattering light, "
         "premium Indian lifestyle look. No text, no letters, no watermark, no logo overlays.")
LAYOUT = " Keep the face and product in the upper two-thirds; the lower third is calm and simple (captions go there)."


def opts():
    a = sys.argv
    cap = int(a[a.index("--cap") + 1]) if "--cap" in a else 1000
    vx = int(a[a.index("--video-extra") + 1]) if "--video-extra" in a else 300
    return cap, vx


def provider():
    a = sys.argv
    p = a[a.index("--provider") + 1] if "--provider" in a else "magnific"
    if p not in ("magnific", "openai"):
        raise SystemExit("gen_influencer.py --provider is magnific (default) or openai")
    if p == "openai" and "--openai-cap" not in a and not M.dry_run():
        raise SystemExit("--provider openai needs --openai-cap <approved USD> (python3 openai_image.py quote)")
    return p


def openai_opts():
    a = sys.argv
    return {"cap_usd": float(a[a.index("--openai-cap") + 1]) if "--openai-cap" in a else 0.0,
            "quality": a[a.index("--openai-quality") + 1] if "--openai-quality" in a else "medium",
            "model_name": a[a.index("--openai-model") + 1] if "--openai-model" in a else O.MODEL}


def product_photo(wd):
    d = os.path.join(wd, "work", "product")
    files = sorted(f for f in os.listdir(d) if f.startswith("product_") and f.endswith(".png")) if os.path.isdir(d) else []
    if not files:
        raise SystemExit("no work/product/product_*.png: run fetch_product.py or ask the editor for product photos")
    return os.path.join(d, files[0])


def is_character(s):
    return s.get("kind") == "character"


def style_ref(wd):
    """Optional look reference the editor drops in (a frame of a reel whose STYLE they like, captions cropped off)."""
    for n in ("style_ref.png", "style_ref.jpg"):
        p = os.path.join(wd, "work", "images", n)
        if os.path.exists(p):
            return p
    return None


def character_sheet_prompt(s):
    return (f"Character design reference: {s['character']}. Full body plus clear face, standing facing the camera, "
            f"friendly expression, plain warm neutral background, even soft light, sharp detail. {s.get('style', '')}. "
            "An original character design. No text, no letters, no watermark.")


def character_shot_prompt(s, l):
    return (f"The same character as in image 1, exactly the same face, crown, jewellery, clothes and colours. "
            f"{l.get('still_prompt', '')}. {s.get('style', '')}. Vertical 9:16 frame, the character's face in the upper "
            "half, the lower third calm and simple (captions may go there). No text, no letters, no watermark.")


def sheet(wd, s):
    out = os.path.join(wd, "work", "images", "influencer_sheet.png")
    if os.path.exists(out):
        return "influencer_sheet: exists (delete it to remake)"
    cap, vx = opts()
    if is_character(s):
        prompt = character_sheet_prompt(s)
        if provider() == "openai":
            try:
                O.generate(wd, prompt, out, "influencer_sheet", **openai_opts())
                return "character sheet: ok (openai) -> work/images/influencer_sheet.png"
            except (Exception, SystemExit) as e:  # noqa: BLE001
                return f"character sheet: FAILED {e}"
        body = {"prompt": prompt, "aspect_ratio": "social_story_9_16", "resolution": "2k"}
        ref = style_ref(wd)
        if ref:  # Mystic: style_reference can't be combined with "model" (400)
            body["style_reference"] = "<b64>" if M.dry_run() else M.jpeg_b64(ref)
        try:
            tid = M.submit(wd, "mystic", body, "influencer_sheet", M.MODELS["mystic"]["cr"], cap, vx)
            M.download(M.poll(wd, "mystic", tid, "influencer_sheet", 600)[0], out)
            return "character sheet: ok -> work/images/influencer_sheet.png" + (" (style ref used)" if ref else "")
        except Exception as e:  # noqa: BLE001
            return f"character sheet: FAILED {e}"
    prompt = (f"Character reference photo of a fictional person: {s['persona']}. Chest-up, facing the camera, relaxed natural smile, "
              "neutral even soft studio light, plain light grey background, sharp focus on the face, realistic Indian features. "
              "An original, invented person who does not resemble any celebrity or real creator. No text, no logo.")
    if provider() == "openai":
        try:
            O.generate(wd, prompt + " Photorealistic photo, natural skin texture.", out, "influencer_sheet", **openai_opts())
            return "influencer_sheet: ok (openai) -> work/images/influencer_sheet.png"
        except (Exception, SystemExit) as e:  # noqa: BLE001
            return f"influencer_sheet: FAILED {e}"
    body = {"prompt": prompt, "aspect_ratio": "social_story_9_16", "resolution": "2k", "model": "realism"}
    try:
        tid = M.submit(wd, "mystic", body, "influencer_sheet", M.MODELS["mystic"]["cr"], cap, vx)
        M.download(M.poll(wd, "mystic", tid, "influencer_sheet", 600)[0], out)
        return "influencer_sheet: ok -> work/images/influencer_sheet.png"
    except Exception as e:  # noqa: BLE001
        return f"influencer_sheet: FAILED {e}"


def shot(wd, s, i, refs):
    l = s["lines"][i]
    out = os.path.join(wd, "work", "images", f"shot_{i}.png")
    if os.path.exists(out):
        return f"shot_{i}: exists (delete it to remake)"
    sheet_png, prod_png = refs
    if is_character(s):
        prompt = character_shot_prompt(s, l)
        if provider() == "openai":
            try:
                O.edit(wd, prompt, [sheet_png], out, f"shot_{i}", **openai_opts())
                return f"shot_{i}: ok (openai) -> work/images/shot_{i}.png"
            except (Exception, SystemExit) as e:  # noqa: BLE001
                return f"shot_{i}: FAILED {e}"
        body = {"prompt": prompt, "aspect_ratio": "social_story_9_16", "resolution": "2k", "output_format": "png",
                "input_image": "<b64>" if M.dry_run() else M.jpeg_b64(sheet_png)}
        cap, vx = opts()
        try:
            tid = M.submit(wd, "flux-klein", body, f"shot_{i}", M.MODELS["flux-klein"]["cr"], cap, vx)
            M.download(M.poll(wd, "flux-klein", tid, f"shot_{i}", 600)[0], out)
            return f"shot_{i}: ok -> work/images/shot_{i}.png"
        except Exception as e:  # noqa: BLE001
            return f"shot_{i}: FAILED {e}"
    person = l.get("with_influencer", l["shot"] == "talk")
    if l["shot"] == "talk":
        scene = (f"The same person as in image 1, talking straight to the camera like a creator's selfie video, "
                 f"holding the product from image 2 naturally near the chest so its label is visible. Setting: {l.get('broll_prompt') or s.get('setting', 'a bright modern Indian home')}. "
                 "Head and shoulders framed in the upper half, mouth relaxed and slightly open, expressive but natural.")
    elif person:
        scene = f"The same person as in image 1 with the product from image 2. {l.get('broll_prompt', '')}"
    else:
        scene = (f"The product from image 1, exactly as it looks (same shape, colour, label and logo; do not redraw the label). "
                 f"{l.get('broll_prompt', '')}")
    if provider() == "openai":
        try:
            O.edit(wd, scene + LAYOUT + " " + STYLE, [sheet_png, prod_png] if person else [prod_png], out, f"shot_{i}",
                   **openai_opts())
            return f"shot_{i}: ok (openai) -> work/images/shot_{i}.png"
        except (Exception, SystemExit) as e:  # noqa: BLE001
            return f"shot_{i}: FAILED {e}"
    body = {"prompt": scene + LAYOUT + " " + STYLE, "aspect_ratio": "social_story_9_16", "resolution": "2k", "output_format": "png"}
    if M.dry_run():
        body["input_image"] = "<b64>"
    elif person:
        body["input_image"], body["input_image_2"] = M.jpeg_b64(sheet_png), M.jpeg_b64(prod_png)
    else:
        body["input_image"] = M.jpeg_b64(prod_png)
    cap, vx = opts()
    try:
        tid = M.submit(wd, "flux-klein", body, f"shot_{i}", M.MODELS["flux-klein"]["cr"], cap, vx)
        M.download(M.poll(wd, "flux-klein", tid, f"shot_{i}", 600)[0], out)
        return f"shot_{i}: ok -> work/images/shot_{i}.png"
    except Exception as e:  # noqa: BLE001
        return f"shot_{i}: FAILED {e}"


def main():
    wd = M.workdir_arg()
    mode = next((a for a in sys.argv[2:] if a in ("sheet", "shots")), None)
    if not mode:
        raise SystemExit(__doc__)
    s = M.load_script(wd)
    if mode == "sheet":
        print(sheet(wd, s))
        return
    sheet_png = os.path.join(wd, "work", "images", "influencer_sheet.png")
    if not os.path.exists(sheet_png):
        raise SystemExit("make and approve the character sheet first (mode 'sheet')")
    refs = (sheet_png, None if is_character(s) else product_photo(wd))
    todo = M.indices(sys.argv[3:], [i for i, l in enumerate(s["lines"]) if l.get("broll_mode") != "input"])
    M.parallel(lambda i: shot(wd, s, i, refs), todo)


if __name__ == "__main__":
    main()
