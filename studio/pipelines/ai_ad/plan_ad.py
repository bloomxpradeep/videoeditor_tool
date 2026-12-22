"""Check an ad script, make the job folder tree, print the credit estimate, write the assembly plan. No paid calls.

usage:
  python3 plan_ad.py <workdir> [--cap 1000] [--sample]
    --sample  writes a sample work/script/script.json first (for dry runs / testing)
    --sample-character  writes a sample character-reel script instead

character reel shape ("kind": "character", ai-character-reel skill):
{
  "kind": "character", "topic": "...", "language": "hindi", "duration": 45,
  "character": "the fixed look of the AI character (used for the sheet and every shot)",
  "style": "render style + setting, e.g. Pixar-style 3D, warm home temple, diyas",
  "lines": [
    {"t_start": 0, "t_end": 5, "beat": "hook|tip|cta", "text": "...", "tts_text": "(optional Devanagari)",
     "shot": "talk|action|still", "still_prompt": "framing + pose + scene", "motion_prompt": "(action) what moves"}
  ]
}
  plan_ad.py maps action -> broll_mode "kling" + broll_prompt = motion_prompt, so gen_broll.py animates those lines.

script.json shape:
{
  "product": "...", "brand": "...", "language": "hinglish", "duration": 30,
  "persona": "fictional creator: age, look, setting (no real person)",
  "lines": [
    {"t_start": 0, "t_end": 3, "beat": "hook", "speaker": "influencer", "text": "...",
     "shot": "talk|broll|product", "broll_mode": "still|kling|input", "broll_prompt": "...",
     "on_screen_text": "...", "claims_source": "page|editor|none"}
  ]
}
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from magnific import MODELS, spent  # noqa: E402

BEATS = [("hook", 0, 3), ("problem", 3, 8), ("product", 8, 20), ("proof", 20, 25), ("cta", 25, 30)]
DIRS = ["input", "exports", "work/product", "work/script", "work/images", "work/audio", "work/motion",
        "work/analysis", "work/scripts", "work/graphics"]

SAMPLE = {
    "product": "Sample Steel Bottle 1L", "brand": "SampleBrand", "language": "hinglish", "duration": 30,
    "persona": "fictional Indian woman, 26, casual athleisure, bright modern apartment, friendly fitness-creator vibe",
    "lines": [
        {"t_start": 0, "t_end": 3, "beat": "hook", "speaker": "influencer", "text": "Ruko! Plastic bottle abhi bhi use kar rahe ho?",
         "shot": "talk", "on_screen_text": "", "claims_source": "none"},
        {"t_start": 3, "t_end": 8, "beat": "problem", "speaker": "vo", "text": "Garmi mein paani do ghante mein garam, aur bottle se ajeeb smell.",
         "shot": "broll", "broll_mode": "still", "broll_prompt": "warm sweaty afternoon, plastic bottle on a desk in sunlight", "on_screen_text": "", "claims_source": "none"},
        {"t_start": 8, "t_end": 14, "beat": "product", "speaker": "vo", "text": "Yeh hai SampleBrand steel bottle, double wall insulation ke saath.",
         "shot": "product", "broll_mode": "kling", "broll_prompt": "the bottle on a kitchen counter, slow gentle light change, condensation", "on_screen_text": "Double wall steel", "claims_source": "page"},
        {"t_start": 14, "t_end": 20, "beat": "product", "speaker": "vo", "text": "Paani 24 ghante thanda, aur bag mein leak bilkul nahi.",
         "shot": "broll", "broll_mode": "still", "broll_prompt": "the bottle inside an open gym bag", "on_screen_text": "24 hr cold", "claims_source": "page"},
        {"t_start": 20, "t_end": 25, "beat": "proof", "speaker": "vo", "text": "Ab sirf 599 rupaye mein, launch offer ke saath.",
         "shot": "product", "broll_mode": "still", "broll_prompt": "hero shot of the bottle on a clean pastel background", "on_screen_text": "Rs 599 only", "claims_source": "page"},
        {"t_start": 25, "t_end": 30, "beat": "cta", "speaker": "influencer", "text": "Link bio mein hai, aaj hi order karo!",
         "shot": "talk", "on_screen_text": "Shop now", "claims_source": "none"},
    ],
}


SAMPLE_CHARACTER = {
    "kind": "character", "topic": "4 things to know before bringing Ganesha home", "language": "hindi", "duration": 45,
    "character": "cute Pixar-style 3D baby Ganesha: gold jewelled crown, red and gold silk dupatta, cream dhoti, "
                 "pearl necklaces, holds a gold modak, small grey mouse nearby",
    "style": "Pixar-style 3D animation still, warm festive home-temple interior, brass diyas, marigold garlands, "
             "soft golden bokeh, cinematic soft light",
    "lines": [
        {"t_start": 0, "t_end": 5, "beat": "hook", "speaker": "character", "shot": "talk",
         "text": "Ek minute! Mujhe ghar laane wale ho? Pehle ye chaar baatein sun lo.",
         "still_prompt": "close-up, raising one hand as if saying wait, eyebrows up, curious smile"},
        {"t_start": 5, "t_end": 10, "beat": "tip", "speaker": "character", "shot": "talk",
         "text": "Pehli baat: ghar ke liye baithi hui murti hi lana, woh sukh aur sthirta laati hai.",
         "still_prompt": "medium shot sitting cross-legged on a small carved throne, blessing hand raised"},
        {"t_start": 10, "t_end": 16, "beat": "tip", "speaker": "character", "shot": "action",
         "text": "Doosri baat: mujhe laal kapde se dhak kar ghar laana.",
         "still_prompt": "a devotee's hands gently draping a red embroidered cloth over him at the doorway",
         "motion_prompt": "the red cloth slowly settles over him, he peeks out and smiles"},
        {"t_start": 16, "t_end": 22, "beat": "tip", "speaker": "character", "shot": "action",
         "text": "Teesri baat: chowki par laal ya peela kapda bichha kar hi mujhe biraajna.",
         "still_prompt": "an empty wooden chowki covered with a red and yellow silk cloth and rose petals, no character",
         "motion_prompt": "rose petals drift down onto the chowki, slow gentle push-in"},
        {"t_start": 22, "t_end": 30, "beat": "tip", "speaker": "character", "shot": "talk",
         "text": "Aur chauthi baat: main aapka mehmaan hoon, mujhe kabhi akela mat chhodna.",
         "still_prompt": "close-up, hand on heart, warm slightly emotional eyes"},
        {"t_start": 30, "t_end": 36, "beat": "tip", "speaker": "character", "shot": "action",
         "text": "Jis ghar mein pyaar se seva hoti hai, wahan main khushi se rehta hoon.",
         "still_prompt": "standing at a decorated doorway with marigold garlands, mouse beside him",
         "motion_prompt": "he waves happily and takes a small step forward, garlands sway gently"},
        {"t_start": 36, "t_end": 42, "beat": "cta", "speaker": "character", "shot": "talk",
         "text": "Comment mein Ganpati Bappa Morya zaroor likhna!",
         "still_prompt": "close-up, both palms together, joyful smile"},
    ],
}


def check_character(s):
    errs, warns = [], []
    lines = s.get("lines") or []
    if not lines:
        errs.append("no lines")
    if not s.get("character"):
        errs.append("missing 'character' (the fixed look of the AI character)")
    dur = s.get("duration", 45)
    words = sum(len(l.get("text", "").split()) for l in lines)
    if lines and not 2.0 * dur <= words <= 2.8 * dur:
        warns.append(f"{words} words for {dur} s ({words / dur:.1f} w/s); aim 2.3-2.6 w/s (~{int(2.45 * dur)} words)")
    prev = 0
    for i, l in enumerate(lines):
        for k in ("t_start", "t_end", "text", "shot", "still_prompt"):
            if k not in l:
                errs.append(f"line {i}: missing {k}")
        if l.get("shot") not in ("talk", "action", "still"):
            errs.append(f"line {i}: shot must be talk|action|still")
        if l.get("t_start", 0) < prev - 0.01:
            errs.append(f"line {i}: overlaps the line before")
        prev = l.get("t_end", prev)
        n = l.get("t_end", 0) - l.get("t_start", 0)
        if l.get("shot") == "talk" and not 2 <= n <= 8:
            errs.append(f"line {i}: talking shots must be 2-8 s")
        if l.get("shot") == "action" and not 3 <= n <= 10:
            warns.append(f"line {i}: action shot is {n:.1f} s; clips are 5 s (slowed or trimmed in the edit)")
        if l.get("shot") == "action" and not l.get("motion_prompt"):
            warns.append(f"line {i}: action shot has no motion_prompt")
    if lines and lines[-1].get("t_end", 0) > dur + 1:
        errs.append(f"lines run to {lines[-1]['t_end']} s, past the {dur} s length")
    if not any(l.get("beat") == "cta" for l in lines):
        warns.append("no 'cta' line")
    return errs, warns, words


def normalize_character(s):
    """Character lines reuse the product pipeline fields: action -> AI video (broll_mode kling), still -> AE push-in."""
    for l in s["lines"]:
        l.setdefault("speaker", "character")
        if l["shot"] == "action":
            l["broll_mode"] = "kling"
            l["broll_prompt"] = l.get("motion_prompt", "")
        elif l["shot"] == "still":
            l["broll_mode"] = "still"
    return s


def estimate_character(s, has_sheet=False):
    """Magnific credits for stills (+ OmniHuman if used) and Higgsfield USD for AI video / the speaker test."""
    lines = s["lines"]
    talk = [l for l in lines if l["shot"] == "talk"]
    action = [l for l in lines if l["shot"] == "action"]
    stills = (0 if has_sheet else 1) + len(lines)
    lip_s = round(sum(l["t_end"] - l["t_start"] for l in talk))
    rows = [
        ("stills (Mystic sheet + FLUX shots)", stills, MODELS["mystic"]["cr"], "base"),
        ("OmniHuman lip-sync seconds (if picked)", lip_s, MODELS["omnihuman"]["cr"], "base"),
    ]
    usd = []
    try:
        import higgsfield as HF
        if HF.has_key():
            usd.append((f"Higgsfield {HF.DEFAULT_BROLL} action clips (5 s)", len(action), HF.quote_cents(HF.DEFAULT_BROLL, 5)))
            usd.append(("Higgsfield Seedance 2 action clips (alt)", len(action), HF.quote_cents("seedance-2", 5)))
            usd.append(("Higgsfield Seedance speaker, all talk seconds", lip_s, HF.quote_cents(HF.SPEAKER_MODEL, 1)))
    except BaseException as e:  # noqa: BLE001 - the free quote failing must not block the plan
        usd.append((f"Higgsfield: no quote ({e})", 0, 0))
    return rows, usd, lip_s


def main_character(wd, s, cap):
    errs, warns, words = check_character(s)
    for w in warns:
        print("WARN", w)
    for e in errs:
        print("ERROR", e)
    if errs:
        raise SystemExit(1)
    rows, usd, lip_s = estimate_character(s, os.path.exists(os.path.join(wd, "work/images/influencer_sheet.png")))
    print(f"\nscript ok: character reel, {len(s['lines'])} lines, {words} words, {s.get('duration', 45)} s")
    print("\nMagnific credit estimate (approximate):")
    for name, n, c, _ in rows:
        print(f"  {name:40s} {n:4d} x ~{c:3d} = ~{n * c}")
    print(f"  already spent ~{spent(wd)}; base cap {cap}")
    print("\nHiggsfield USD estimate (approximate, free /estimate quotes):")
    for name, n, c in usd:
        print(f"  {name:40s} {n:4d} x ${c / 100:.2f} = ~${n * c / 100:.2f}")
    print(f"  talking shots: pick ONE provider after a 1-shot test (OmniHuman ~{lip_s * MODELS['omnihuman']['cr']} cr, "
          f"Higgsfield speaker above, or HeyGen Turbo ~${lip_s * 0.05:.2f})")
    json.dump(assembly(s), open(os.path.join(wd, "work/analysis/assembly_plan.json"), "w"), indent=2)
    md = [f"# Character reel: {s.get('topic', '')}", "", f"_Character: {s['character']}_", ""]
    for l in s["lines"]:
        md.append(f"- **{l['t_start']}-{l['t_end']} s** [{l.get('beat', '')}/{l['shot']}] {l['text']}"
                  + f"  _(scene: {l['still_prompt']}"
                  + (f"; motion: {l['motion_prompt']}" if l.get("motion_prompt") else "") + ")_")
    open(os.path.join(wd, "work/script/script.md"), "w").write("\n".join(md) + "\n")
    print("\nwrote work/script/script.md, work/analysis/assembly_plan.json")


def check(s):
    errs, warns = [], []
    lines = s.get("lines") or []
    if not lines:
        errs.append("no lines")
    words = sum(len(l.get("text", "").split()) for l in lines)
    dur = s.get("duration", 30)
    if not 2.0 * dur <= words <= 2.8 * dur:
        warns.append(f"{words} words for {dur} s ({words / dur:.1f} w/s); aim 2.3-2.6 w/s (~{int(2.45 * dur)} words)")
    prev = 0
    for i, l in enumerate(lines):
        for k in ("t_start", "t_end", "speaker", "text", "shot"):
            if k not in l:
                errs.append(f"line {i}: missing {k}")
        if l.get("t_start", 0) < prev - 0.01:
            errs.append(f"line {i}: overlaps the line before")
        prev = l.get("t_end", prev)
        if l.get("shot") == "talk" and not 1 <= l["t_end"] - l["t_start"] <= 8:
            errs.append(f"line {i}: talking shots must be 1-8 s")
        if l.get("shot") in ("broll", "product") and l.get("broll_mode", "still") not in ("still", "kling", "input"):
            errs.append(f"line {i}: broll_mode must be still|kling|input")
        if l.get("on_screen_text") and l.get("claims_source") not in ("page", "editor", "none"):
            warns.append(f"line {i}: on-screen claim with no claims_source; mark page/editor or ask the editor")
        if l.get("claims_source") == "inferred":
            warns.append(f"line {i}: INFERRED claim '{l['text']}': confirm with the editor or remove")
    got = {l.get("beat") for l in lines}
    for b, _, _ in BEATS:
        if b not in got:
            warns.append(f"no '{b}' beat")
    if lines and lines[-1].get("beat") == "cta" and any(l["t_end"] > dur - 0.5 for l in lines if l.get("beat") != "cta"):
        warns.append("non-CTA voice runs into the last 0.5 s")
    return errs, warns, words


def estimate(s, has_sheet=False):
    lines = s["lines"]
    talk = [l for l in lines if l["shot"] == "talk"]
    broll = [l for l in lines if l["shot"] in ("broll", "product")]
    stills = (0 if has_sheet else 1) + len(talk) + sum(1 for l in broll if l.get("broll_mode", "still") != "input")
    kling = sum(1 for l in broll if l.get("broll_mode") == "kling")
    lip_s = sum(l["t_end"] - l["t_start"] for l in talk)
    rows = [
        ("stills (Mystic / ref model)", stills, MODELS["mystic"]["cr"], "base"),
        ("OmniHuman lip-sync seconds", round(lip_s), MODELS["omnihuman"]["cr"], "base"),
        ("Kling i2v 5 s clips", kling, MODELS["kling-2.6"]["cr"], "video"),
    ]
    return rows, sum(n * c for _, n, c, _ in rows)


def assembly(s):
    """Timeline the Premiere build follows: V1 picture, V2 captions + punch text (AE), V3 end screen, A1 mix."""
    v1 = []
    for i, l in enumerate(s["lines"]):
        if l["shot"] == "talk":
            src = f"work/motion/talk_{i}.mp4"
        elif l.get("broll_mode") == "kling" or l["shot"] == "action":
            src = f"work/motion/broll_{i}.mp4"
        elif l.get("broll_mode") == "input":
            src = "input/<editor clip>"
        else:
            src = f"work/images/shot_{i}.png (AE push-in)"
        v1.append({"line": i, "t_start": l["t_start"], "t_end": l["t_end"], "src": src})
    dur = s.get("duration", 30)
    return {"size": [1080, 1920], "fps": 30, "duration": dur, "V1": v1,
            "V2": [{"src": "work/graphics/captions.mov", "t_start": 0, "t_end": dur}],
            "V3": [{"src": "work/graphics/end_screen.mov", "t_start": dur - 4, "t_end": dur}],
            "A1": [{"src": "work/audio/mix.wav", "t_start": 0, "t_end": dur}],
            "export": "exports/<Brand>_<Product>_Ad_v1.mp4"}


def main():
    args = [a for a in sys.argv[1:]]
    cap, vx = 1000, 300
    if "--cap" in args:
        cap = int(args[args.index("--cap") + 1])
    if "--video-extra" in args:
        vx = int(args[args.index("--video-extra") + 1])
    wd = os.path.abspath(next((a for a in args if not a.startswith("--") and not a.isdigit()), os.getcwd()))
    for d in DIRS:
        os.makedirs(os.path.join(wd, d), exist_ok=True)
    sp = os.path.join(wd, "work/script/script.json")
    if ("--sample" in args or "--sample-character" in args) and not os.path.exists(sp):
        json.dump(SAMPLE_CHARACTER if "--sample-character" in args else SAMPLE, open(sp, "w"), indent=2, ensure_ascii=False)
        print("wrote sample work/script/script.json")
    if not os.path.exists(sp):
        raise SystemExit("work/script/script.json not found; write it first (or pass --sample / --sample-character)")
    s = json.load(open(sp))
    if s.get("kind") == "character":
        # The other scripts read broll_mode / broll_prompt: write the mapped fields back so they see action lines.
        if not check_character(s)[0]:
            json.dump(normalize_character(s), open(sp, "w"), indent=2, ensure_ascii=False)
        main_character(wd, s, cap)
        return
    errs, warns, words = check(s)
    for w in warns:
        print("WARN", w)
    for e in errs:
        print("ERROR", e)
    if errs:
        raise SystemExit(1)
    rows, total = estimate(s, os.path.exists(os.path.join(wd, "work/images/influencer_sheet.png")))
    print(f"\nscript ok: {len(s['lines'])} lines, {words} words")
    print("\ncredit estimate (approximate):")
    for name, n, c, _ in rows:
        print(f"  {name:32s} {n:4d} x ~{c:3d} = ~{n * c}")
    used = spent(wd)
    base = sum(n * c for _, n, c, k in rows if k == "base")
    clip = MODELS["kling-2.6"]["cr"]
    print(f"  {'TOTAL':32s} ~{total}   (already spent ~{used}; base cap {cap} for stills + lip-sync, +{vx} for AI video = {cap + vx})")
    if used + base > cap:
        print(f"  OVER BASE CAP by ~{used + base - cap}: fewer stills (reuse the sheet / product photos) or shorter talking shots")
    elif used + total > cap + vx:
        print(f"  OVER by ~{used + total - cap - vx}: switch a kling line to broll_mode 'still' (AE push-in)")
    else:
        room = cap + vx - used - total
        if room >= clip:
            print(f"  room for {room // clip} more Kling clip(s) (~{room} left): set broll_mode 'kling' on a product/hero line if it helps")
    json.dump(assembly(s), open(os.path.join(wd, "work/analysis/assembly_plan.json"), "w"), indent=2)
    md = [f"# {s.get('brand', '')} {s.get('product', '')}: 30 s ad script", ""]
    for l in s["lines"]:
        md.append(f"- **{l['t_start']}-{l['t_end']} s** [{l.get('beat', '')}/{l['shot']}] {l['speaker']}: {l['text']}"
                  + (f"  _(on screen: {l['on_screen_text']})_" if l.get("on_screen_text") else ""))
    open(os.path.join(wd, "work/script/script.md"), "w").write("\n".join(md) + "\n")
    print("\nwrote work/script/script.md, work/analysis/assembly_plan.json")


if __name__ == "__main__":
    main()
