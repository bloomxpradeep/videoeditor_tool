"""Voice-over with ElevenLabs eleven_v3, one file per script line, fitted to the line's slot, then laid out as vo.wav.

usage:
  python3 tts.py <workdir> --voices ID1,ID2,ID3     render line 0 in each voice -> work/audio/voice_test_<id>.mp3 (editor picks)
  python3 tts.py <workdir> --voice ID [n ...]        render lines (default all) -> work/audio/vo_<n>.wav + work/audio/vo.wav
  add --dry-run for sine placeholders.

Key in ~/.elevenlabs_key (header xi-api-key; this key has TTS permission only, so /v2/voices may 401 — take voice IDs
from the editor or memory). Text: a line's "tts_text" if given (e.g. Devanagari for Hindi pronunciation), else "text".
Hindi / Hinglish -> language_code "hi". Output mp3_44100_192 -> 48 kHz mono wav.
A take longer than its slot is sped up with atempo up to 1.15x; past that the script prints OVER and the line needs fewer words.
ElevenLabs bills characters, not Magnific credits: the ledger notes characters only (not counted against the cap).
"""
import json, os, subprocess, sys, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import magnific as M  # noqa: E402

API = "https://api.elevenlabs.io/v1/text-to-speech/{}?output_format=mp3_44100_192"
MAX_TEMPO = 1.15


def arg(name):
    a = sys.argv
    return a[a.index(name) + 1] if name in a else None


def say(wd, voice, text, lang, out_mp3, seconds=3):
    if M.dry_run():
        M.placeholder(out_mp3, seconds)
        return
    key = open(os.path.expanduser("~/.elevenlabs_key")).read().strip()
    body = {"text": text, "model_id": "eleven_v3", "voice_settings": {"stability": float(os.environ.get("TTS_STAB", "0.5")), "similarity_boost": 0.75}}
    if lang in ("hindi", "hinglish"):
        body["language_code"] = "hi"
    req = urllib.request.Request(API.format(voice), data=json.dumps(body).encode(),
                                 headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            open(out_mp3, "wb").write(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"ElevenLabs HTTP {e.code} {e.read()[:300].decode(errors='replace')}")
    M.ledger(wd, f"elevenlabs tts {os.path.basename(out_mp3)} {len(text)} chars (ElevenLabs credits, not Magnific)")


def fit(src, dst, slot):
    """Trim edge silence, speed up to MAX_TEMPO if needed, write 48 k mono wav. Returns (seconds, tempo, over)."""
    trim = "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", trim, "-ac", "1", "-ar", "48000", dst], check=True)
    d = M.duration(dst)
    tempo = 1.0
    if d > slot - 0.1:
        tempo = min(MAX_TEMPO, d / (slot - 0.15))
        tmp = dst + ".tmp.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", dst, "-af", f"atempo={tempo:.3f}", tmp], check=True)
        os.replace(tmp, dst)
        d = M.duration(dst)
    return d, tempo, d > slot


def layout(wd, s):
    """Place every vo_<n>.wav at its t_start in one track the length of the ad."""
    dur = s.get("duration", 30)
    ins, filt = [], []
    for i, l in enumerate(s["lines"]):
        p = os.path.join(wd, "work", "audio", f"vo_{i}.wav")
        if os.path.exists(p):
            ins += ["-i", p]
            ms = int(l["t_start"] * 1000)
            filt.append(f"[{len(ins) // 2 - 1}:a]adelay={ms}|{ms}[a{i}]")
    if not filt:
        raise SystemExit("no vo_<n>.wav files yet")
    labels = "".join(f"[{f.split('[')[-1]}" for f in filt)
    graph = ";".join(filt) + f";{labels}amix=inputs={len(filt)}:normalize=0,apad,atrim=0:{dur}[o]"
    out = os.path.join(wd, "work", "audio", "vo.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", graph, "-map", "[o]", "-ar", "48000", "-ac", "1", out], check=True)
    return out


def main():
    wd = M.workdir_arg()
    s = M.load_script(wd)
    lang = s.get("language", "hinglish").lower()
    adir = os.path.join(wd, "work", "audio")
    os.makedirs(adir, exist_ok=True)
    if arg("--voices"):
        l = s["lines"][0]
        for v in arg("--voices").split(","):
            out = os.path.join(adir, f"voice_test_{v}.mp3")
            say(wd, v, l.get("tts_text") or l["text"], lang, out)
            print(f"voice {v}: work/audio/voice_test_{v}.mp3")
        print("Play these to the editor (copy to exports/ so they show in the player) and save the pick to memory.")
        return
    voice = arg("--voice")
    if not voice:
        raise SystemExit("--voice ID required (pick one with --voices first)")
    todo = M.indices(sys.argv[2:], range(len(s["lines"])))
    over = []
    for i in todo:
        l = s["lines"][i]
        slot = l["t_end"] - l["t_start"]
        mp3, wav = os.path.join(adir, f"vo_{i}.mp3"), os.path.join(adir, f"vo_{i}.wav")
        say(wd, voice, l.get("tts_text") or l["text"], lang, mp3, max(1, slot - 0.5))
        d, tempo, is_over = fit(mp3, wav, slot)
        print(f"line {i}: {d:.2f}s in a {slot:.2f}s slot" + (f", sped up {tempo:.2f}x" if tempo > 1 else "") + (" OVER" if is_over else ""))
        if is_over:
            over.append(i)
    out = layout(wd, s)
    dur = s.get("duration", 30)
    last_non_cta = max((l["t_start"] + M.duration(os.path.join(adir, f"vo_{i}.wav"))
                        for i, l in enumerate(s["lines"]) if l.get("beat") != "cta" and os.path.exists(os.path.join(adir, f"vo_{i}.wav"))), default=0)
    print(f"vo.wav written ({M.duration(out):.2f}s). Last non-CTA voice ends at {last_non_cta:.2f}s (CTA starts {dur - 5}s).")
    if over:
        print(f"OVER slot even at {MAX_TEMPO}x: lines {over}. Shorten those lines (ask the editor) and re-run them.")


if __name__ == "__main__":
    main()
