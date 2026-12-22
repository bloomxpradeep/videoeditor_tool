---
name: client-edit
description: Edit a client's raw footage (talking-head reel, product reel, podcast clip) into a finished 9:16 video in that client's style, in Reel Studio. Reads the job's client profile (client.md, brand/, refs/, client memory), keeps the brand fixed, and gives every video fresh B-roll, effects, captions and music by checking the client's history. Use when a Studio job has a client profile and the editor asks to edit footage, or names a client ("edit this for gemsguruji").
---

# Client edit: raw footage → finished reel in the client's style

The job's system prompt has a **Client** section: the client's `client.md`, their files and their memory index. It also gives the exact `client_history.py` commands with full paths. That section is the brief. The house memory still applies under it.

**Precedence:** this job's chat > client profile + client memory > house memory > your defaults.

## 0. Read before planning
1. Read the client's memory files that bear on this video (the index is in the prompt). Then read the house-memory files that bear on it.
2. If `client.md` says "_(not set yet…)_" for something this video needs (logo placement, caption look…), ask the editor once with AskUserQuestion. Then write the answer into `client.md`, so you never ask again.
3. Look at `refs/` if the video type matches a reference reel: grab a few frames with ffmpeg to see the look. Never copy its words or footage.
4. Run `client_history.py used <client_dir> --last 10`. That list is off-limits for this video, unless the editor asked to reuse something (see 5).

## 1. Plan (show the editor before building)
Write a short plan: the cut, the hook, which text/caption style, B-roll beats with search terms, transitions and zoom pattern, grade, music. Say in one line how it differs from the last video. Wait for approval if the client's profile asks for it, or if the plan spends money.

## 2. Build
Use the usual house pipeline and its memory rules: transcription (whisper large-v3-turbo), picking the loud takes, RMS cut points, no dead air, smooth cuts, IG safe zone, Premiere via the premiere-pro MCP, AE text via ae_run.py.
- **Brand, the same every time:** the logo from `brand/` at the profile's placement, the brand colours and fonts, the CTA / end card, intro and outro if set.
- **Creative, fresh every time:**
  - B-roll: new search terms, and no clip ID or file hash from the history. Different footage for a similar beat.
  - Effects: another transition set, zoom/reveal pattern and grade preset than the last videos. Write the effect scripts fresh; don't reload last reel's blocks with new colours.
  - Captions: a style from the client's allowed styles that is not among the 3 newest in the history. Vary the animation and box too.
  - Music: a track not in the history (new ElevenLabs Music generation or another approved track from `music/`).
- As you pick each of these, record it in `work/edit_manifest.json` (format: `client_history.py --help`).

## 3. Reuse only on request
If the editor says "same captions as last video", "reuse the B-roll from <job>", or the system prompt has a REUSE line:
- run `client_history.py show <client_dir> "<job>"`;
- reuse exactly the named parts (same clip files/IDs, same caption style and settings…), and keep everything else fresh;
- put `"reused_from": {"job": ..., "parts": [...]}` in the manifest.

## 4. Export and log
1. Export to `exports/` (MP4 + the Premiere project).
2. Run `client_history.py log <client_dir> <work folder> --job "<job name>"`. Do it again after any re-export that changed B-roll, effects, captions or music. The newest entry is what counts.
3. Save feedback:
   - about this client (their taste, their brand, their don'ts) → the client's `memory/` folder plus a line in its MEMORY.md;
   - about every client → the house memory;
   - a new fixed brand fact (logo spot, CTA text) → `client.md` itself.

## Never
- Mix one client's logo, CTA or product into another client's video.
- Edit someone else's client profile on the editor's behalf without saying so in chat.
- Skip the history check because "it's a quick edit".
