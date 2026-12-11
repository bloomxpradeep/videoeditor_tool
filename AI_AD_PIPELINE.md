# AI Product Ad Pipeline — implementation brief for Claude Code

> **How to use this file:** open Claude Code in this repo (`Adobe_Premiere_Pro_MCP/`) and say
> *"Read AI_AD_PIPELINE.md and implement it. Ask me the open questions first."*

Goal: add a new job type to **Reel Studio**. It turns a **product URL** into a finished **30-second 9:16 AI ad**:

```
product URL → ad script → AI influencer image → AI talking-influencer video → original or AI B-roll
→ premium subtitles → mood BGM → CTA end screen → export (Premiere project + MP4)
```

---

## 0. Rules for Claude Code (read first)

1. **Don't break the existing raw-footage editing flow.** Everything here is additive. Read a file fully before editing it.
2. **Verify every paid API endpoint and parameter name against the live docs before writing code.** Use `https://docs.magnific.com/llms.txt` and `https://elevenlabs.io/docs/llms-full.txt`. Endpoints marked *(verify)* below were found in docs/search but not tested.
3. **No paid API calls while implementing** unless the user approves each one. Test with mocks or dry-run flags. Polling a task status is free; creating a task costs credits.
4. **API keys stay in single-line files** (`~/.magnific_key`, `~/.elevenlabs_key`, plus any new ones below). Read them in scripts, never print or log them, and never commit them.
5. Follow the existing script style in `~/Movies/<client>/<job>/work/scripts/`: `gen_images.py`, `gen_motion.py`, `make_bgm.py`. That means Python 3 stdlib `urllib` (no new pip deps unless needed), submit → poll every 5 s with a max-time cap, `ThreadPoolExecutor` for parallel jobs, **no automatic retries on paid calls**, and a credit ledger in `analysis/credits_ledger.txt`.
6. Every wait loop needs a max-time cap and must exit when the process it waits on is gone (see the existing `STUDIO_PROMPT` in `studio/server/agent.ts`).

---

## 1. What already exists (don't rebuild)

| Piece | Where | Notes |
|---|---|---|
| Chat UI + agent | `studio/server/agent.ts`, `studio/ui/src/*` | Claude Agent SDK, `cwd` = job workdir, `settingSources: ['user','project','local']`, Claude Code preset system prompt + `STUDIO_PROMPT` + shared memory |
| Premiere control | `premiere-pro` MCP (this repo, `src/`) | Only MCP passed into jobs (`userMcpServers()` in `agent.ts`) |
| After Effects | `aerender` + JSX build scripts (e.g. `build_ak360w.jsx`) | AE text styles library `~/Movies/_studio/text_styles/studio_text_styles.jsx` |
| Subtitles / typography | `studio/server/typography.ts`, `TypographyPanel.tsx`, Whisper, `words.py`, `ak_words.jsx` | Styles: karaoke, boxHighlight, goldPunch, pill, etc. A "Typography" block from the panel must be followed exactly |
| AI stills | Magnific Mystic (`gen_images.py`) | `POST https://api.magnific.com/v1/ai/mystic`, header `x-magnific-api-key` |
| AI motion | Magnific Kling 2.5 Pro image-to-video (`gen_motion.py`) | Image sent as base64 |
| Music | ElevenLabs Music `composition_plan` (`make_bgm.py`) | Lets the music lift land on exact timestamps |
| SFX / ducking | `make_audio.py` | |
| Job folders | `studio/server/jobs.ts` | Store: `~/Movies/_studio/jobs/<id>/`. The editor's player shows `exports/`, `input/`, `images/` and the workdir root |
| House-style memory | `SHARED_MEMORY` dir (see `agent.ts`) | `MEMORY.md` index, injected every turn |

---

## 2. Target pipeline (per job)

Work-folder layout (same convention as existing jobs):

```
<workdir>/
  input/            # product photos the editor uploads, optional raw B-roll
  exports/          # final MP4s (shown in the player)
  work/
    product/        # page.json, page.md, product_*.png (downloaded from the URL)
    script/         # script.json, script.md
    images/         # influencer_sheet.png, shot_*.png
    audio/          # vo.wav, bgm.mp3, sfx.wav, mix.wav
    motion/         # talk_*.mp4, broll_*.mp4
    analysis/       # credits_ledger.txt, words.json, logs
    scripts/        # copies of the pipeline scripts used (for re-runs)
    graphics/       # AE renders
```

### Step 1 — Product URL → ad script
- Fetch the page with **WebFetch** (already auto-approved). Pull out: product name, brand, price, offer, 3–5 real benefits, specs, review snippets, image URLs, and brand colors if visible.
- Save `work/product/page.json` and download the main product images to `work/product/` with a stdlib Python script.
- If WebFetch returns an empty or JS-only page, ask the editor to upload product photos and paste the key details. **Optional:** a Firecrawl key (`~/.firecrawl_key`) for JS-heavy stores.
- Write `work/script/script.json` for **30 s at about 2.3–2.6 words/sec** (≈70 words). Structure:
  - Hook 0–3 s
  - Problem 3–8 s
  - Product + demo 8–20 s
  - Proof / offer 20–25 s
  - CTA 25–30 s
- Each line carries: `t_start`, `t_end`, `speaker` (influencer / VO), `text`, `shot` (talk / broll / product), `broll_prompt`, `on_screen_text`.
- **Claims rule:** only state benefits, numbers and offers that appear on the product page. Mark anything inferred and ask.
- Show the script with **AskUserQuestion** (approve / edit / regenerate) before spending any credits.

### Step 2 — AI influencer / creator image
- First make one **character sheet** (front face, half body, neutral light) → `images/influencer_sheet.png`. Every later shot uses it as a reference so the face stays the same.
- Use the real product photos as reference images so the product isn't redrawn wrong.
- Models on the existing Magnific key *(verify params)*:
  - **Nano Banana Pro** — `POST /v1/ai/text-to-image/nano-banana-pro`, `reference_images` (up to 14), `aspect_ratio`, `resolution`
  - **Seedream 5.0 Pro Edit** — `POST /v1/ai/text-to-image/seedream-v5-pro-edit`, `reference_images` (1–10, base64 or URL)
  - Fallback: Mystic (already used)
- Shot stills: `images/shot_<n>.png` (influencer holding or using the product, 9:16).
- **Never create a lookalike of a real person or creator.** Invent the persona: age, style, setting, matched to the product's audience.

### Step 3 — AI talking-influencer video
1. **Voice:** ElevenLabs TTS `eleven_v3` (Hindi or English per the editor's choice) → `audio/vo.wav`. Fit it to the 30 s timing, adjusting speed or line breaks if needed. Let the editor pick from 2–3 voices on the first job and save the choice to memory.
2. **Lip-sync** *(verify each)*:
   - **OmniHuman 1.5** — `POST /v1/ai/video/omni-human-1-5` (`image_url`, `audio_url`): expressive talking head with gestures. Default.
   - **Veed Fabric 1.0** — `POST /v1/ai/lip-sync/veed-fabric-1-0` (`image_url`, `audio_url`, `resolution` 480p/720p): cheaper portrait talker.
   - **Latent Sync** — `POST /v1/ai/lip-sync/latent-sync` (`video_url`, `audio_url`): re-lip-syncs an existing moving clip (e.g. a Kling 3 clip of the influencer walking or holding the product).
3. Split the VO by script line so each talking shot is short (3–8 s). That's cheaper and safer than one long clip.

> ⚠️ These lip-sync endpoints take **public URLs**, not base64. See §4 Gap A.

### Step 4 — B-roll (original or AI)
- If the editor uploaded footage to `input/`, use it first. Reuse the existing cut / analysis logic: whisper, cutlist.
- Otherwise use **Kling 3** image-to-video via Magnific (upgrade from Kling 2.5 Pro). Find the exact path under `/api-reference/video/kling-v3/overview` in the Magnific docs. Use **Kling 3 Omni** when a reference video should drive motion or style.
- Start frames come from Step 2 stills (product hero, lifestyle, close-ups). Keep the camera nearly still; AE adds push-ins and transitions (same house rule as `gen_motion.py`). Always add the negative prompt: `text, letters, watermark, logo, morphing, extra fingers, distorted face, flicker`.

### Step 5 — Premium subtitles
- Whisper on `audio/vo.wav` → word timings (`words.py` pattern) → AE captions using the style from the Typography panel. Default to `karaoke` or `boxHighlight` if none is given.
- Put `on_screen_text` from the script (price, offer, key benefit) on screen as separate punch text (`goldPunch` / `multiline`).

### Step 6 — Mood BGM + SFX
- ElevenLabs Music with `composition_plan`, like `make_bgm.py`. Choose mood and genre from the product category. Instrumental only, no vocals.
- Line the sections up with the script beats: hook hit at 0 s, lift at the product reveal, final hit on the CTA.
- Optional SFX: ElevenLabs sound effects (`/v1/sound-generation`, `eleven_text_to_sound_v3`) for whooshes and pops on cuts. Mix and duck under the VO with `make_audio.py` logic.

### Step 7 — CTA end screen + assembly
- Last 3–5 s: product cutout or hero image, product name, price/offer, CTA ("Shop now", "Link in bio", "Order on <site>"), brand colors, optional logo, and an AI disclosure line if required (see §6).
- Build it in AE as a reusable JSX template (`end_screen.jsx`) driven by a JSON of fields, so future ads only change the data.
- Assemble in Premiere through the MCP: talk shots + B-roll + AE graphics + mix. Export to `exports/<Brand>_<Product>_Ad_v1.mp4` (1080×1920, 30 fps) and save the `.prproj`.

---

## 3. Credit control (must-have)

- Before Steps 2–4, show an **estimate** with AskUserQuestion (number of stills, lip-sync seconds, Kling clips → approx credits) and get approval. Respect a per-job **credit cap** (ask the editor; suggested default 1000, like the AK360 job).
- Generate **stills first and get approval**, then animate. Never animate unapproved stills.
- No automatic retries on create calls; log every task ID and status to `analysis/credits_ledger.txt`.
- Run up to 2–3 tasks in parallel; Magnific limits concurrent requests per model.

---

## 4. Gaps to implement

### Gap A — Public file hosting for lip-sync inputs (required)
The lip-sync endpoints need publicly reachable `image_url` / `audio_url`.
- Add `studio/pipelines/ai_ad/upload_public.py`. It uploads a local file to a **Cloudflare R2 or AWS S3 bucket** and returns a **presigned GET URL that expires in about 1 hour**.
- Credentials go in `~/.r2_key` (JSON: `account_id`, `access_key_id`, `secret_access_key`, `bucket`). Sign the request yourself (SigV4 in stdlib) or use `boto3` if it's already installed. Ask before adding a dependency.
- Delete the uploaded objects at the end of the job.
- First check whether any lip-sync endpoint also accepts base64. If so, prefer that and skip hosting for that model.

### Gap B — Make the workflow reusable
- Create a **Claude Code skill** `ai-product-ad` (Studio loads user skills because `settingSources` includes `'user'`):
  - Source in the repo: `studio/skills/ai-product-ad/SKILL.md`, with helper scripts in `studio/pipelines/ai_ad/`
  - Installed to `~/.claude/skills/ai-product-ad/` by `scripts/setup-studio-mac.sh`, and included by `scripts/make-studio-kit.sh` so other Macs get it
  - `SKILL.md` contains §2, §3 and §6 in short form, plus the exact script commands
- Shared helper `studio/pipelines/ai_ad/magnific.py` with `submit(path, body)`, `poll(path, task_id, max_s)` and `ledger(line)`, reused by all generators. Suggested script set:
  - `fetch_product.py`
  - `gen_influencer.py`
  - `tts.py`
  - `lipsync.py`
  - `gen_broll.py`
  - `make_bgm.py` (adapted)
  - `end_screen.jsx`

### Gap C — Small Studio changes
- `studio/server/agent.ts` → `STUDIO_PROMPT`: add one line about `~/.r2_key` (and `~/.firecrawl_key` / `~/.gemini_key` if used), plus: *"For a product URL → AI ad request, use the ai-product-ad skill."*
- Optional UI: a "New AI ad" button in `JobSidebar.tsx` that creates a job and pre-fills the first message: `Make a 30 s AI ad for <url>. Language: <Hindi/English>. Credit cap: <n>.`
- `setup-studio-mac.sh`: ask for the new keys the same way it asks for Magnific/ElevenLabs (Enter skips).

### Optional providers (only if the editor wants them)
- **Gemini API (Veo 3.1)** in `~/.gemini_key` for 1–2 premium hero shots with native audio. More expensive; behind an explicit ask.
- **Firecrawl** for product pages WebFetch can't read.
- **OpenAI GPT Image** (added 2026-12-11): `studio/pipelines/ai_ad/openai_image.py` (gen / edit / check / quote) plus `gen_influencer.py --provider openai`. It uses an API key in `~/.openai_key`, saved from the Studio sidebar (`/api/openai`, this Mac only). A ChatGPT subscription can't be called from scripts. It's billed per image in USD under `--openai-cap`, with the ledger tag `provider=openai`. The default model is `gpt-image-2.5-sunburst` at 1088×1920, centre-cropped to 1080×1920.
- MCP servers (Magnific MCP, fal MCP, HeyGen MCP) are **not needed** for this pipeline. Scripts give better cost control. If one is added later, `userMcpServers()` must be extended, because today it only forwards `premiere-pro`.

---

## 5. Open questions — ask the user before coding

1. Default language for the VO and subtitles: Hindi, English, or Hinglish?
2. Default credit cap per ad, and Magnific plan limits?
3. Default formats: 9:16 only, or also 1:1 / 16:9?
4. R2 or S3 for temporary hosting? Who creates the bucket?
5. Default subtitle style and end-screen look (brand kit per client, or one house template)?
6. Talking style: mostly the influencer on camera, or mostly VO over B-roll?

---

## 6. Compliance and quality guardrails

- Script claims come **only** from the product page or the editor. No invented numbers, reviews or medical/financial claims.
- The AI influencer is a fictional persona. **No resemblance to real people or creators**, and no real people's names.
- Check whether the ad platform and ASCI (India) rules require disclosing AI-generated / virtual influencer content. Keep a toggle for a small "AI-generated" label on the end screen.
- Use product images only from the client's own page or uploads.
- QA before export: lip-sync drift < 2 frames, no text artifacts in AI frames, product label and logo look correct, VO ends before the CTA hit, loudness about −14 LUFS for social.

---

## 7. Definition of done

- [ ] A dry run (mock API responses) creates the full folder tree, script, ledger and assembly plan with zero paid calls
- [ ] One real end-to-end test on a sample product URL, approved step by step, gives `exports/*_Ad_v1.mp4` (30 s ±1 s, 1080×1920) and a `.prproj`
- [ ] Credits spent are logged and stay under the cap
- [ ] The `ai-product-ad` skill installs from `setup-studio-mac.sh` and appears in a fresh Studio job
- [ ] The existing raw-footage edit flow still works (smoke test one old job)
- [ ] `npm run typecheck` in `studio/` passes
