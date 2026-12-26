---
name: ai-product-ad
description: Make a 30 s 9:16 AI product ad from a product URL in Reel Studio. Covers the script from the product page, a fictional AI influencer, lip-synced talking shots (OmniHuman), stills or Kling B-roll, Hinglish subtitles, BGM + SFX, an AE CTA end screen, and Premiere assembly + export. Use when the editor asks for an AI ad / AI video from a product link, or a job starts with "Generate AI Video".
---

# AI product ad: product URL → 30 s 9:16 ad

Scripts live in `__PIPELINE__` (Python 3 stdlib). Run them with the job's work folder as the first argument, e.g.
`python3 __PIPELINE__/plan_ad.py "$PWD"`. Every paid script accepts `--dry-run`, `--cap N` and `--video-extra N`.

**Defaults** (the editor's first message or the "Generate AI Video" form overrides them):
- Language: Hinglish. The VO is Hindi speech, and `text` / subtitles are in Latin script. Put a Devanagari `tts_text` per line if pronunciation needs it.
- Style: mixed. The influencer is on camera for the hook and the CTA, with VO over product B-roll in the middle and about 8–12 s of lip-sync in total.
- Budget: **1000 cr base cap** (stills + lip-sync), plus **+300 cr only for Magnific AI video (Kling, fallback)**, so 1300 is the hard total.
- AI video clips go to **Higgsfield first**, in USD, within the form's "Higgsfield $" cap (default $5 ≈ 5–13 clips). Animate products and objects, not people.
- Format: 9:16 1080×1920, 30 fps, 30 s ± 1.

## Rules
- **Client profile:** if the job's system prompt has a Client section, its client.md and client memory override the defaults here (brand, logo, CTA, language, caps). Follow its No-repeats steps too: check `client_history.py used` before picking B-roll, captions and music, keep `work/edit_manifest.json`, and log after export.
- **Claims:** state only benefits, numbers, prices, offers and reviews that are on the product page or come from the editor. Mark anything else `"claims_source": "inferred"` and ask. No medical or financial claims, and no invented reviews.
- **Persona:** the influencer is an invented person (age, look, setting matched to the buyer). Never a lookalike of a real person or creator, and never a real name.
- **Product images:** only from the client's page or the editor's uploads. Never let the AI redraw the label; the product photo is always passed as a reference.
- **Money:**
  - No paid call before the editor approves it in AskUserQuestion.
  - Stills come first and are approved before any animation.
  - No automatic retries (each retry bills again).
  - Every task goes in `work/analysis/credits_ledger.txt`. The scripts enforce the cap and stop with a message; never bypass it, ask the editor instead.
- Only Magnific models marked `verified` in `magnific.py` run. Kling 3, Nano Banana Pro, Seedream 5, Veed Fabric and Latent Sync are not in the docs yet. Check their API reference page before enabling one.
- **AI disclosure:** the end screen has an `ai_label` toggle, on by default. Ask the editor whether the platform or the ASCI guidelines for virtual influencers need it.
- House-style memory still applies: IG safe zone, box-highlight text, BGM level, no stars or light sweeps, and the AE gotchas.

## Steps

### 1. Product → script (free)
1. WebFetch the URL. Pull out the product, brand, price, offer, 3–5 real benefits, specs, short review snippets, image URLs, brand colours and the logo URL. Write them to `work/product/details.json`, then run
   `python3 __PIPELINE__/fetch_product.py "$PWD" work/product/details.json`.
   This downloads the photos to `work/product/product_<n>.png` and writes `page.md`.
2. **If the page is empty or JS-only**, or no photos were saved: ask the editor to drop product photos into the chat and paste the key details.
3. Write `work/script/script.json`. Its shape is in the `plan_ad.py` docstring.
   - Aim for about 70 words (2.3–2.6 words/s).
   - Beats: hook 0–3, problem 3–8, product 8–20, proof 20–25, CTA 25–30.
   - Each line has `t_start`, `t_end`, `beat`, `speaker` (influencer/vo), `text`, `shot` (talk/broll/product), `broll_mode` (still/kling/input), `broll_prompt`, `on_screen_text` and `claims_source`. Add `persona` at the top.
   - Talk lines are 1–8 s each.
4. Run `python3 __PIPELINE__/plan_ad.py "$PWD"`. Fix every ERROR and read the WARNs.
5. **Gate 1, AskUserQuestion:** show `work/script/script.md` plus the credit estimate. The options are approve, edit, or regenerate. Nothing paid has run yet.

### 2. Influencer + stills (paid, Magnific)
1. `gen_influencer.py "$PWD" sheet` makes `work/images/influencer_sheet.png` (Mystic, about 50 cr).
   - **Gate 2:** show the sheet and approve the face. To remake it, delete the file and re-run, after the editor agrees.
2. `gen_influencer.py "$PWD" shots` makes `work/images/shot_<n>.png` (FLUX.2 Klein, about 40 cr each). The sheet and the product photo are the references.
   - **Gate 3:** show the stills and check that the product label and logo are right and there's no text garbage. Remake single shots by number: `gen_influencer.py "$PWD" shots 3`.

### 2b. GPT Image (OpenAI): any still, opt-in
Use it when the editor asks for GPT/OpenAI images, or approves it as the image provider. It's also the best pick for text in the image: poster, thumbnail and CTA cards, and product shots where the label must stay readable. Mystic + style reference stays the pick for Pixar-style or ref-matched scenes.
- The key is in `~/.openai_key`; the editor connects it in the Studio sidebar ("Connect OpenAI"). `python3 __PIPELINE__/openai_image.py check` is a free key check.
- **Cost is in USD, billed per image:** about $0.02 low, $0.06 medium (default), $0.15 high, from `openai_image.py quote --quality Q --n N`. Show the $ total in the approval card and pass the approved amount as `--openai-cap`.
- Influencer: `gen_influencer.py "$PWD" sheet|shots --provider openai --openai-cap <USD> [--openai-quality medium]`. Shots go through edit with the same references (the sheet + the product photo).
- Any other still: `python3 __PIPELINE__/openai_image.py "$PWD" gen --prompt "..." --out work/images/<name>.png --openai-cap <USD>`, or `edit ... --ref <photo> [--ref ...]` for re-shoots from the real product photo ("image 1" in the prompt is the first ref; say "keep the label and logo exactly").
  - Defaults: 9:16 at 1080×1920. Also `--aspect 16:9|1:1|4:5`. `--transparent` gives a PNG with alpha for stickers and text elements.
- Text cards: put the exact words in quotes in the prompt and keep Hinglish in Latin script. Check the spelling before using a card.
- A content-policy refusal costs nothing. Reword the prompt; never resend the same one. The ledger tag is `provider=openai` (cents), and there are no retries.

### 3. Voice (ElevenLabs)
- **First AI ad (no voice saved in memory yet):** run `tts.py "$PWD" --voices ID1,ID2,ID3`. Copy the test files to `exports/` so the editor can play them, and save their pick to the shared memory.
  - Match the voice to the persona's gender.
  - The key has TTS permission only, so `/v2/voices` may fail. Known IDs: Krishna `AjXQOpH4n4AfHj9MJQaA` (Hindi male) and Liam `TX3LPaxmHKxFdv7VOQHJ`. Ask the editor for female voice IDs from their ElevenLabs library.
- Then run `tts.py "$PWD" --voice ID`. This writes `work/audio/vo_<n>.wav` per line, fitted to the slot (up to 1.15×), plus `vo.wav`.
- Re-write any line reported OVER. The VO must end before the CTA hit.

### 4. Talking shots (paid, needs ~/.r2_key)
- Run `lipsync.py "$PWD"`. It uploads the shot and its voice to R2 (presigned links, 1 h), runs OmniHuman 1.5 at 720p, writes `work/motion/talk_<n>.mp4`, and deletes the uploads.
- If `~/.r2_key` is missing: ask the editor to create it. It's JSON with `account_id`, `access_key_id`, `secret_access_key` and `bucket`. Then test with `r2.py selftest "$PWD"`.
- **HeyGen Avatar 6 (opt-in, only when the editor asks or approves it as a fallback):** `lipsync.py "$PWD" <n...> --provider heygen --heygen-cap <approved USD>`.
  - It uploads the still and our `vo_<n>.wav` to HeyGen itself (no R2) and writes a 1080×1920 `talk_<n>.mp4` lip-synced to our voice.
  - The key is in `~/.heygen_key`. `python3 __PIPELINE__/heygen.py check` is a free key check.
  - Price at 1080p: Avatar 6 **Turbo $0.05/s (default)**, Standard $0.10/s (`--heygen-model heygen-avatar-6`). So a 15 s talking part costs about $0.75 with Turbo. The ledger tag is `provider=heygen` (cents).
- **Higgsfield speaker (EXPERIMENTAL, within the Higgsfield cap):** `lipsync.py "$PWD" <n> --provider higgsfield --higgsfield-cap <USD>` (Seedance 2.0 reference-to-video, about $0.87 for a 4–5 s line). Offer it as a one-shot test next to OmniHuman. Use it for the rest only if the lip sync passes and the editor picks it.
- `--prompt "<text>"` overrides the talking motion prompt for any provider.

### 5. B-roll
- `still` lines: the approved still with an AE push-in and parallax. This is free and the default.
- `kling` lines (AI video): **Higgsfield first** (editor decision 2026-12-12). Run `gen_broll.py "$PWD" --provider higgsfield --higgsfield-cap <approved USD>`. It writes `work/motion/broll_<n>.mp4`. Use it on 1–2 hero product shots.
  - The default model is Kling 3.0 std, 720p, sound off: about $0.36 per 5 s clip. Add `--higgsfield-model seedance-2` (about $0.87) for people or complex motion.
  - The USD cap comes from the job's first message ("Higgsfield first, approved cap $X"). Show the $ total in the approval card before running.
  - `python3 __PIPELINE__/higgsfield.py check` is a free key and price check. The API has no balance call; an empty balance stops with `not_enough_credits` and costs nothing.
  - **Fallback:** Magnific Kling 2.6 Pro (`gen_broll.py "$PWD"` with no provider, about 325 cr each, from the `--video-extra` allowance). Use it only if Higgsfield has no budget or fails and the editor picks it.
- `input` lines: the editor's own footage in `input/`. Cut it with the usual whisper/cutlist flow.

### 6. Music + mix (ElevenLabs)
1. `make_bgm.py "$PWD" --mood <beauty|fitness|tech|food|fashion|home|kids|spiritual|default>` writes `work/audio/bgm.mp3`. It's instrumental and timed to the beats.
2. `make_audio.py "$PWD" --make-sfx` writes `work/audio/mix.wav`:
   - voice at −14 LUFS
   - music normalised to −15, ducked, then −16 dB
   - a whoosh on each cut type change and a pop on punch text
   - a final pass to −14 LUFS

### 7. Subtitles, punch text, end screen (AE)
- **Subtitles:**
  - Whisper large-v3-turbo on `work/audio/vo.wav` gives word timings (the `words.py` pattern). Build AE captions in the Typography-panel style; with no panel block, use `boxHighlight`.
  - Hinglish is in Latin script, at y ≈ 1290 (IG safe zone).
  - Hide the subtitles while punch text or the end screen is on screen.
- **Punch text:** each line's `on_screen_text` becomes `goldPunch` / box-highlight text. Every text line is its own layer.
- **End screen:**
  1. Write `work/graphics/end_screen.json` with:
     - `product_image`: prefer a clean cut-out or the approved hero still
     - `logo`: `work/product/logo.png` or `""`
     - `name`, `offer` and `cta` ("Shop now", "Link in bio", "Order on <site>")
     - `ai_label`
     - `colors`: `bg`, `accent`, `accent_text`, `cta_bg` and `text`, from the brand colours
  2. Run `python3 __PIPELINE__/ae_run.py "$PWD" end_screen --render`. This writes `work/graphics/end_screen_v<N>.mp4` (4 s).
  3. It refuses to run if the open AE project has unsaved work.

### 8. Assembly + export (Premiere MCP)
- Follow `work/analysis/assembly_plan.json`:
  - V1: talk clips, B-roll and stills, in line order. Smooth cuts follow house memory.
  - V2: AE captions and punch text.
  - V3: the end screen over the last 4 s.
  - A1: `work/audio/mix.wav`.
- Sequence 1080×1920 at 30 fps.
- Export to `exports/<Brand>_<Product>_Ad_v1.mp4` with the MediaIO systempresets `.epr` (Premiere may add `_1`; rename it). Save the `.prproj` in the work folder.
- **QA (Gate 5):**
  - Lip-sync drift < 2 frames.
  - No text artifacts in AI frames.
  - Product label and logo are right.
  - The VO ends before the CTA hit.
  - Loudness is about −14 LUFS: `ffmpeg -i <mp4> -af ebur128 -f null -`.
  - `ffprobe` shows 30 s ± 1 at 1080×1920.
- Report the credits spent, read from the ledger.

## Magnific out of credits (exit code 3)
AI video already goes to Higgsfield first (step 5). This section covers the Magnific paths (stills, OmniHuman, the Kling fallback).
`gen_broll.py` and `lipsync.py` exit with code **3** and a `MAGNIFIC_NO_CREDITS:` line when Magnific answers 402. Nothing was charged. The line lists the fallback quotes: **Higgsfield first** (USD, key in `~/.higgsfield_key`), then **OpenArt** (credits, `openart` CLI). Show them to the editor with AskUserQuestion: approve one, top up Magnific, or switch the line to `still`. Never switch on your own.
- **AI video (B-roll):**
  - Higgsfield: `gen_broll.py "$PWD" <n...> --provider higgsfield --higgsfield-cap <approved USD>`.
    - Kling 3.0 std, 720p, sound off: about $0.36 per 5 s clip.
    - `--higgsfield-model seedance-2` costs about $0.87.
    - `python3 __PIPELINE__/higgsfield.py check` is a free key and price check.
  - OpenArt: `--provider openart --openart-cap <approved>`.
    - `kling-3-omni` costs about 175 credits; `byte-plus-seedance-2-mini` about 200.
    - Check the balance with `python3 __PIPELINE__/openart.py status`.
  - The script prints a `CHECK:` note if a clip isn't 9:16 or about 5 s.
- **AI speaker (talking shots):** `lipsync.py "$PWD" <n...> --provider higgsfield --higgsfield-cap <approved USD>`.
  - This is EXPERIMENTAL: Seedance 2.0 reference-to-video with the shot still plus our voice, about $0.17/s, so ~$0.87 for a 4–5 s line.
  - Voice lines must be 2–15 s.
  - Always check the lip sync before using a clip, and lay our `vo_<n>.wav` over it in the edit.
  - HeyGen Avatar 6 (when `~/.heygen_key` exists) is the next speaker option: `--provider heygen --heygen-cap <approved USD>`. Avatar 6 Turbo, $0.05/s.
  - OpenArt has no speaker model.
  - Otherwise, offer a Magnific top-up or the credit-free local SadTalker route.
- **Stills never come from Higgsfield or OpenArt.** With no Magnific credits, stills use the credit-free local route.
- With an editor-approved `--openai-cap`, stills can also come from GPT Image (see 2b).
- Each provider has its own currency and cap. Ledger tags are `provider=higgsfield` (cents), `provider=heygen` (cents), `provider=openai` (cents) and `provider=openart` (credits). No retries.

## Dry run
`AI_AD_DRY_RUN=1` with any script makes no network calls. You get mock tasks, grey placeholder media and `[DRY]` ledger lines. Use it to test changes to the pipeline.
