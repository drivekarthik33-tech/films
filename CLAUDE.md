# Film repo: instructions for Claude Code sessions

This repo makes videos as code. Claude Code on the web writes them; GitHub Actions renders them.
Nothing renders on the user's own machines.

## Before any video work

Read `skills/video-director/SKILL.md` and follow it: its phases, build contract, timeline schema
(`references/briefs.md` §2) and definition of done. It is the house method for every film.

## Who does what

| Step | Where | How |
|---|---|---|
| Script, timeline, scene code | this session | edit files under `films/<id>/`, commit, push |
| Still images | Actions → Cloudflare Workers AI, FLUX.1 [schnell] | `films/<id>/images.json` |
| Voice + word timings | Actions → Kokoro on CPU | `films/<id>/narration.json` → `voice.json` |
| Render, mix, captions, QA | Actions → Playwright + ffmpeg + skill QA | `pipeline/run_film.py` |
| Finished MP4 | GitHub Release `<id>-r<run>` | master stage only |

Every push that touches `films/**` starts `.github/workflows/render.yml` for the films it changed.
The workflow commits results back to the same branch as `[render] ...`:
`assets/img/*`, `voice.json`, `qa/report.md`, `qa/*_sheet.jpg`, `qa-log.txt`.

## Making a film

1. `films/<id>/film.json`: `{"title", "stage": "assets", "width": 1920, "height": 1080, "fps": 30, "draftFps": 15}`.
   Optional `"music": {"src": "assets/music.mp3", "gainDb": -20}` and `"cues": [{"src", "at", "gainDb"}]`.
2. Write `narration.json` (voice-led films) and `images.json`. Push. Wait (below).
3. Read `voice.json`: copy its `vo` into `timeline.json`, set `meta.vo.status` to `RENDERED`, and
   cue beats from the measured words. Look at the images in `assets/img/` before using them.
4. Write `timeline.json` and `index.html` (page contract: `DUR`, `FPS`, `READY`, `seek(t)`;
   fetch `timeline.json` / `voice.json` / `assets/` by relative URL; the hook is on screen at frame 0).
   Check it in the sandbox with `python3 skills/video-director/scripts/check_timeline.py films/<id>/timeline.json`.
5. Set `"stage": "draft"`, push, wait, then read `qa/report.md` and LOOK at `qa/hook_sheet.jpg`,
   `qa/beats_sheet.jpg` and `qa/phone_sheet.jpg`. Fix the worst three problems, one per push.
6. When the draft is right, set `"stage": "master"` and push. A QA FAIL blocks the release unless
   `film.json` has `"qaWaiver": "<reason>"`. Give the user the release link.

Waiting: run `bash pipeline/wait_for_render.sh 540` (exit 3 means still running: run it again).
Don't poll in a tight loop. A 5–6 min film takes roughly 30–90 min to master on the runner.

## Copyright guardrail (main rule)

Everything this repo makes must be original and free of copyright or trademark problems.
- Prompts describe original, fictional subjects in plain words. Never name an artist, studio, film,
  show, game, character, brand, product, logo, celebrity, real private person or trademarked landmark,
  and never ask for "in the style of", "inspired by" or a lookalike. `pipeline/prompt_guard.py` blocks the
  common cases and appends the originality clause to every prompt; it is a floor, not the whole rule.
- After each image arrives, LOOK at it. Reject it (change `seed`) if it shows readable text, a logo or
  brand mark, a recognisable landmark, a lookalike of a known character or real person, or a signature.
  Record the check in images.json: `"review": {"ok": true, "notes": "what you checked"}`. Master refuses
  any image without it.
- Music, sound effects and fonts: only files made in this repo or with a licence that allows commercial
  use; write the source and licence next to the file (`assets/CREDITS.md`). Never use clips, songs or
  footage from other videos.
- Facts, quotes and data on screen are restated in our own words, with the source in CREDITS.md.

## Rules

- Images: Cloudflare's free allowance is 10,000 Neurons a day, about 170 images at 1024×1024.
  Only changed prompts are regenerated. Cloudflare takes no seed, so every take is random: the
  committed image is the take; change `seed` in images.json only to ask for a new one. Images come back square
  (1024×1024) as far as we know: compose prompts with room to crop to 16:9 and use `object-fit: cover`.
- FLUX.1 [schnell] only (Apache 2.0, fine for monetised channels). Never FLUX.1 [dev] (non-commercial).
- Never write a token, key or password into the repo. Secrets live in repo Settings → Secrets → Actions:
  `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`.
- Don't commit `build/` (rendered video and audio). MP4s go to Releases, drafts to run artifacts (7 days).
- This repo is public: nothing private in scripts, prompts or commit messages.
- Never merge to `main` or delete releases unless the user asks in this session.
- Keep each session to one film: start a fresh session for the next one (cheaper on usage).
