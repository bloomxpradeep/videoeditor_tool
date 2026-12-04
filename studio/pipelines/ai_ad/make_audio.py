"""Final ad mix: voice + ducked BGM + optional whoosh/pop SFX on cuts, loudness to -14 LUFS for social.

usage:
  python3 make_audio.py <workdir> [--music-db -16] [--make-sfx] [--dry-run]
  --make-sfx  first generates work/audio/sfx_whoosh.mp3 + sfx_pop.mp3 (ElevenLabs eleven_text_to_sound_v3, 1 s each)
  -> work/audio/mix.wav (ad length, 48 kHz stereo)

Levels (house memory): voice at -14 LUFS; BGM loudness-normalised to -15, side-chain ducked under the voice, then the
music track at --music-db (default -16 dB, roughly 26 dB under the voice). Whoosh on each cut into B-roll,
pop on each on-screen punch text; SFX at -6 dB. Final pass: loudnorm I=-14 TP=-1.
"""
import json, os, subprocess, sys, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import magnific as M  # noqa: E402

SFX = {"whoosh": "short soft cinematic whoosh transition, airy, clean, no impact", "pop": "small soft UI pop, bubbly click, clean"}


def make_sfx(wd):
    key = None if M.dry_run() else open(os.path.expanduser("~/.elevenlabs_key")).read().strip()
    for name, text in SFX.items():
        out = os.path.join(wd, "work", "audio", f"sfx_{name}.mp3")
        if os.path.exists(out):
            continue
        if M.dry_run():
            M.placeholder(out, 1)
            continue
        body = {"text": text, "duration_seconds": 1.0, "prompt_influence": 0.5, "model_id": "eleven_text_to_sound_v3"}
        req = urllib.request.Request("https://api.elevenlabs.io/v1/sound-generation?output_format=mp3_44100_192",
                                     data=json.dumps(body).encode(), headers={"xi-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                open(out, "wb").write(r.read())
        except urllib.error.HTTPError as e:
            print(f"sfx {name}: HTTP {e.code} {e.read()[:200].decode(errors='replace')}")
            continue
        M.ledger(wd, f"elevenlabs sfx {name} (ElevenLabs credits)")


def main():
    wd = M.workdir_arg()
    s = M.load_script(wd)
    a = sys.argv
    music_db = float(a[a.index("--music-db") + 1]) if "--music-db" in a else -16.0
    adir = os.path.join(wd, "work", "audio")
    if "--make-sfx" in a:
        make_sfx(wd)
    dur = s.get("duration", 30)
    vo, bgm = os.path.join(adir, "vo.wav"), os.path.join(adir, "bgm.mp3")
    for p in (vo, bgm):
        if not os.path.exists(p):
            raise SystemExit(f"missing {os.path.relpath(p, wd)} (run tts.py / make_bgm.py first)")
    ins = ["-i", vo, "-i", bgm]
    fc = [f"[0:a]aformat=channel_layouts=stereo,aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11,apad,atrim=0:{dur},asplit=2[v][key]",
          f"[1:a]aformat=channel_layouts=stereo,aresample=48000,apad,atrim=0:{dur},afade=t=out:st={dur - 1.2}:d=1.2,loudnorm=I=-15:TP=-1.5:LRA=11[m0]",
          "[m0][key]sidechaincompress=threshold=0.03:ratio=4:attack=20:release=350[md]",
          f"[md]volume={music_db}dB[m]"]
    mix = ["[v]", "[m]"]
    hits = []
    for i, l in enumerate(s["lines"]):
        if i and l["shot"] != s["lines"][i - 1]["shot"]:
            hits.append(("whoosh", max(0, l["t_start"] - 0.35)))
        if l.get("on_screen_text"):
            hits.append(("pop", l["t_start"] + 0.15))
    n = 2
    for name, t in hits:
        p = os.path.join(adir, f"sfx_{name}.mp3")
        if not os.path.exists(p):
            continue
        ins += ["-i", p]
        ms = int(t * 1000)
        fc.append(f"[{n}:a]aformat=channel_layouts=stereo,aresample=48000,adelay={ms}|{ms},volume=-6dB[s{n}]")
        mix.append(f"[s{n}]")
        n += 1
    fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0,atrim=0:{dur},loudnorm=I=-14:TP=-1:LRA=11,aresample=48000[o]")
    out = os.path.join(adir, "mix.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(fc), "-map", "[o]", "-ac", "2", out], check=True)
    print(f"mix.wav written ({M.duration(out):.2f}s): music {music_db} dB, {n - 2} SFX hits")


if __name__ == "__main__":
    main()
