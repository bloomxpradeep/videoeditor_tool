"""Check an ad script, make the job folder tree, print the credit estimate, write the assembly plan. No paid calls.

usage:
  python3 plan_ad.py <workdir> [--cap 1000] [--sample]
    --sample  writes a sample work/script/script.json first (for dry runs / testing)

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
        elif l.get("broll_mode") == "kling":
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
    if "--sample" in args and not os.path.exists(sp):
        json.dump(SAMPLE, open(sp, "w"), indent=2, ensure_ascii=False)
        print("wrote sample work/script/script.json")
    if not os.path.exists(sp):
        raise SystemExit("work/script/script.json not found; write it first (or pass --sample)")
    s = json.load(open(sp))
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
