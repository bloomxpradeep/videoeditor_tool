"""Original instrumental BGM timed to the script beats: ElevenLabs Music composition_plan (same approach as the house make_bgm.py).

usage: python3 make_bgm.py <workdir> [--mood beauty|fitness|tech|food|fashion|home|kids|spiritual|veena|default] [--dry-run]
  -> work/audio/bgm.mp3

Sections follow the beats in script.json: hook hit at 0 s, lift at the product reveal, final hit on the CTA.
The plan asks for 1.5 s extra, because ElevenLabs tracks often wind down early; make_audio.py trims to the ad length.
Instrumental only. Bills ElevenLabs credits (not Magnific); logged in the ledger without a cap count.
"""
import json, os, sys, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import magnific as M  # noqa: E402

MOODS = {
    "beauty":   ["modern Indian pop instrumental", "108 BPM", "F major", "fresh, glowing, confident", "soft plucks", "light percussion", "airy pads", "subtle sitar sparkle"],
    "fitness":  ["energetic Indian fusion instrumental", "122 BPM", "A minor", "driving, motivating", "punchy drums", "dhol accents", "bass pulse"],
    "tech":     ["sleek modern electronic instrumental", "115 BPM", "C minor", "clean, smart, futuristic", "tight beat", "synth arps", "glassy pads"],
    "food":     ["playful upbeat Indian instrumental", "104 BPM", "G major", "warm, tasty, happy", "ukulele", "tabla groove", "claps"],
    "fashion":  ["stylish Indo-western groove instrumental", "112 BPM", "D minor", "chic, confident", "deep house beat", "sitar hook", "bass"],
    "home":     ["warm feel-good Indian acoustic instrumental", "98 BPM", "D major", "cosy, trustworthy", "acoustic guitar", "soft tabla", "piano"],
    "kids":     ["bright cheerful instrumental", "118 BPM", "C major", "fun, bouncy", "marimba", "claps", "glockenspiel"],
    "spiritual": ["Indian spiritual instrumental", "100 BPM", "A minor", "uplifting, devotional", "tanpura drone", "bansuri", "santoor", "soft tabla groove", "temple bell accents"],
    "veena":    ["gentle Indian devotional instrumental", "90 BPM", "D major", "sweet, serene, auspicious", "melodic veena lead", "tanpura drone", "soft temple bell accents", "light tabla"],
    "default":  ["modern upbeat Indian ad instrumental", "110 BPM", "E minor", "positive, catchy, premium", "tight drums", "tabla accents", "plucked synth hook", "warm bass"],
}
NEG = ["vocals", "singing", "spoken words", "choir words", "horror", "lo-fi hiss"]
SECTION_STYLE = {
    "hook":    ["starts immediately on a strong hit, no silence", "short attention-grabbing riff"],
    "problem": ["drops back, lighter, a little tension", "sits under a voice"],
    "product": ["a clear lift on the first beat: the product reveal", "full groove, still under a voice"],
    "proof":   ["confident, steady groove", "sits under a voice"],
    "tip":     ["gentle steady devotional groove", "soft and sparse, sits under a voice"],
    "cta":     ["final big hit on beat one, then rings out to the end", "no new elements"],
}


def plan(s, mood):
    secs, cur = [], None
    for l in s["lines"]:
        b = l.get("beat", "product")
        if cur and cur["beat"] == b:
            cur["end"] = l["t_end"]
        else:
            cur = {"beat": b, "start": l["t_start"], "end": l["t_end"]}
            secs.append(cur)
    secs[0]["start"] = 0
    secs[-1]["end"] = s.get("duration", 30) + 1.5
    # ElevenLabs Music rejects sections under 3 s: fold a short section into its neighbour (keeps the beat of the longer one)
    i = 0
    while len(secs) > 1 and i < len(secs):
        x = secs[i]
        if x["end"] - x["start"] >= 3.0:
            i += 1
            continue
        j = i + 1 if i + 1 < len(secs) else i - 1
        y = secs[j]
        y["start"], y["end"] = min(x["start"], y["start"]), max(x["end"], y["end"])
        if x["end"] - x["start"] > y["end"] - y["start"] - (x["end"] - x["start"]):
            y["beat"] = x["beat"]
        secs.pop(i)
        i = 0
    sections = []
    for x in secs:
        sections.append({"section_name": x["beat"].title(), "duration_ms": int((x["end"] - x["start"]) * 1000), "lines": [],
                         "positive_local_styles": SECTION_STYLE.get(x["beat"], ["sits under a voice"]),
                         "negative_local_styles": ["silence", "vocals"]})
    return {"positive_global_styles": MOODS.get(mood, MOODS["default"]) + ["instrumental"], "negative_global_styles": NEG, "sections": sections}


def main():
    wd = M.workdir_arg()
    s = M.load_script(wd)
    a = sys.argv
    mood = a[a.index("--mood") + 1] if "--mood" in a else "default"
    out = os.path.join(wd, "work", "audio", "bgm.mp3")
    p = plan(s, mood)
    json.dump(p, open(os.path.join(wd, "work", "analysis", "bgm_plan.json"), "w"), indent=2)
    if M.dry_run():
        M.placeholder(out, s.get("duration", 30) + 1.5)
        M.ledger(wd, f"elevenlabs music bgm.mp3 mood={mood} (ElevenLabs credits)")
        return
    key = open(os.path.expanduser("~/.elevenlabs_key")).read().strip()
    req = urllib.request.Request("https://api.elevenlabs.io/v1/music?output_format=mp3_44100_192",
                                 data=json.dumps({"composition_plan": p}).encode(),
                                 headers={"xi-api-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            open(out, "wb").write(r.read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"ElevenLabs music HTTP {e.code} {e.read()[:400].decode(errors='replace')}")
    M.ledger(wd, f"elevenlabs music bgm.mp3 mood={mood} (ElevenLabs credits)")
    print(f"bgm.mp3 written ({M.duration(out):.1f}s, mood {mood}); plan in work/analysis/bgm_plan.json")


if __name__ == "__main__":
    main()
