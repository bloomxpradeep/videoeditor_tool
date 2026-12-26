---
name: ai-character-reel
description: Make a 30–60 s 9:16 AI character reel from a topic in Reel Studio. An animated character (e.g. a Pixar-style 3D baby Ganesha, or a mascot) talks to camera in first person; a hook, N tips and a CTA. Covers our own script, a consistent character sheet, shot stills, the ElevenLabs voice, talking shots (lip-sync), Higgsfield AI video for action shots, devotional or mood BGM, optional subtitles, and Premiere assembly + export. Use when a job starts with "Generate AI Video: make a ... AI character reel", or the editor asks for a talking-character / devotional AI reel from a topic.
---

# AI character reel: topic → 30–60 s 9:16 reel

The reel pattern is one invented animated character speaking to the viewer, like "Rukiye! Mujhe ghar la rahe ho? Pehle ye 4 baatein jaan lo". It has 8–11 shots of about 4–6 s each, in a warm cinematic setting.
- Talking close-ups and medium shots carry the voice.
- Action shots illustrate each tip.
- The original look has no on-screen text. Subtitles are optional.

The scripts are the AI-ad pipeline in `__PIPELINE__` (Python 3 stdlib). Run them with the job's work folder as the first argument. All money rules of the ai-product-ad skill apply:
- No paid call before the editor approves it in AskUserQuestion.
- Stills are approved before any animation.
- No automatic retries.
- The ledger and caps are enforced by the scripts; never bypass them.
- `AI_AD_DRY_RUN=1` makes no network calls.

**Defaults** (the job's first message overrides them):
- Hindi speech, 45 s, 9:16 1080×1920 at 30 fps.
- Magnific cap 1000 cr for stills (+ OmniHuman if picked).
- **Higgsfield $ cap** for AI video, first choice; the default is $5.

## Rules
- **Client profile:** if the job's system prompt has a Client section, its client.md and client memory override the defaults here (brand, logo, CTA, language, caps). Follow its No-repeats steps too: check `client_history.py used` before picking B-roll, captions and music, keep `work/edit_manifest.json`, and log after export.
- **Our own script and design.** A reference reel the editor shows is a *style* reference only. Never copy its words, its exact character design, its frames, or its voice. Write new lines in our own words.
- **Religious and devotional content:** be respectful and stick to commonly followed practice. Don't promise outcomes ("this will make you rich"), and add no medical or financial claims. When a custom varies by region, phrase it softly ("maana jaata hai…"). Deities are shown dignified and loving, never comic or mocking.
- **Character consistency:** one character sheet, and every shot uses it as the reference. Stop and remake shots that drift (crown, colours, face) before animating anything.
- House memory still applies: IG safe zone, spiritual BGM kept low, smooth cuts, no stars, sparkles or light sweeps.

## Steps

### 1. Script (free)
1. Write `work/script/script.json` with `"kind": "character"`. The shape and a sample are in the `plan_ad.py` docstring (`--sample-character`).
   - Top level: `topic`, `language`, `duration`, `character` (the fixed look, specific: face, crown or headwear, clothes, colours, props, companion) and `style` (render style + setting + light).
   - Lines:
     - Beats are a hook (0–5 s), then `tip` lines (one per numbered point, often a talk line plus an action line), then a `cta` (comment or share).
     - Speed is 2.3–2.6 words/s.
     - Talk lines run 2–8 s. Action lines are about 5 s.
     - About 60–70 % of lines are `talk`, the rest `action`, plus optional `still` (an AE push-in, free).
   - Each line has `text`, an optional Devanagari `tts_text`, and `still_prompt` (framing + pose + expression + scene). Action lines also have `motion_prompt` (what moves, one simple action).
   - Vary the framing: close-up, medium, wide, a prop-only shot, a doorway or arrival shot.
2. Run `python3 __PIPELINE__/plan_ad.py "$PWD"`. Fix every ERROR and read the WARNs. It maps action lines to AI video and prints Magnific credits plus Higgsfield USD quotes.
3. **Gate 1, AskUserQuestion:** show `work/script/script.md` (with the character line) plus the cost estimate. The options are approve, edit, or regenerate.

### 2. Character sheet (paid)
- If the editor dropped a style frame, save it, with captions cropped off, as `work/images/style_ref.png`. Mystic uses it as `style_reference`. Its lighting carries over.
- Run `python3 __PIPELINE__/gen_influencer.py "$PWD" sheet` (Mystic 2k 9:16, about 50 cr), or `--provider openai --openai-cap <USD>`.
- **Gate 2:** show `work/images/influencer_sheet.png`. To remake it, delete the file and re-run, after the editor agrees.

### 3. Shot stills (paid)
- Run `gen_influencer.py "$PWD" shots` (FLUX.2 Klein with the sheet as reference, about 40 cr each). This writes `work/images/shot_<n>.png`.
- **Gate 3:** show all the stills together, e.g. an ffmpeg tile grid copied to `exports/`. Check that the character is the same in every shot and there is no text garbage. Remake single shots by number.

### 4. Voice (ElevenLabs)
- **First character reel:** test 3 voices on line 0 with `tts.py "$PWD" --voices ID1,ID2,ID3` and copy the files to `exports/`. Use gentle, warm, young or child-like Hindi voices for a baby deity. Save the editor's pick to memory.
- Then run `tts.py "$PWD" --voice ID`. Re-write any line reported OVER.

### 5. Talking shots (paid): test one shot, then pick a provider
Lip-sync on a stylised face (for example a trunk instead of lips) is uncertain, so test before spending on all the lines.
1. Run **one** talk line on each candidate the editor approves:
   - Higgsfield speaker: `lipsync.py "$PWD" <n> --provider higgsfield --higgsfield-cap <USD>`. This is Seedance 2.0, about $0.87 per 4–5 s, and EXPERIMENTAL.
   - OmniHuman 1.5: `lipsync.py "$PWD" <n>`, about 30 cr/s, needs `~/.r2_key`.
   - HeyGen Avatar 6 Turbo: `--provider heygen --heygen-cap <USD>` at $0.05/s.
   - Character reels use a character motion prompt by default. Override it with `--prompt "<text>"`, kept neutral: no props or actions, or the model invents them.
2. Show the test clips. The editor picks one provider, then the rest of the talk lines run on it.
3. If none looks right, the free option is the still with a gentle AE push-in and a soft head-bob, with the voice over it.

### 6. Action shots (paid, Higgsfield first)
- Run `gen_broll.py "$PWD" --provider higgsfield --higgsfield-cap <approved USD>`. The default is Kling 3.0 std (about $0.36 per 5 s); add `--higgsfield-model seedance-2` (about $0.87) for character motion. This writes `work/motion/broll_<n>.mp4`.
- The prompt is the line's `motion_prompt` plus a character-consistency suffix. Keep each prompt to one simple action.
- Magnific Kling is the fallback only if the editor picks it.

### 7. Music + mix
- `make_bgm.py "$PWD" --mood spiritual` (or a mood that fits a non-devotional character).
- Then `make_audio.py "$PWD"`. Skip `--make-sfx` for devotional reels unless the editor wants it. Keep the music low, about 26 dB under the voice, per house memory.

### 8. Text, assembly, export
- **Subtitles:** ask the editor. The default for IG retention is a small Hinglish caption row in Latin script at y ≈ 1290, using the readable-phrase caption style. Number badges on the tips ("1", "2"…) are optional.
- **Premiere** follows `work/analysis/assembly_plan.json`:
  - V1: talk and action clips in line order, with 0.2 s dissolves between shots.
  - A1: `work/audio/mix.wav`.
  - Sequence 1080×1920 at 30 fps. Clips from Higgsfield or HeyGen may be 24/25 fps; conform them.
- Export to `exports/<Topic>_Reel_v1.mp4` with the MediaIO systempresets `.epr`, and save the `.prproj`.
- **QA:**
  - Lip sync < 2 frames.
  - Same character in every shot.
  - No AI text artifacts.
  - About −14 LUFS.
  - The length matches.
- Report the spend per provider from `work/analysis/credits_ledger.txt` (Magnific cr, Higgsfield $, HeyGen $).
