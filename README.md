# Films as code, rendered in the cloud

Videos are written as code (HTML + `seek(t)`), then built by GitHub Actions:

- **Images:** FLUX.1 [schnell] on Cloudflare Workers AI (free daily allowance)
- **Voice:** Kokoro (`af_heart`), on the runner's CPU, with measured word timings
- **Render:** headless Chromium (Playwright) frame by frame → ffmpeg H.264, loudness −14 LUFS
- **QA:** the video-director skill's `check_timeline.py` and `qa_video.py`
- **Output:** MP4 + SRT as a GitHub Release (master), or a run artifact (draft)

`CLAUDE.md` is the working guide. `films/hello-cloud/` is a 10-second smoke test.

## Layout

```
.github/workflows/render.yml   the build, on every push that changes films/**
pipeline/                      run_film.py, gen_images.py, tts.py, render.mjs, wait_for_render.sh
skills/video-director/         the method (MIT, from github.com/win4r/video-director)
films/<id>/                    film.json, narration.json, images.json, timeline.json, index.html
```

## Run one film by hand

Actions → render → Run workflow → film: `hello-cloud`, stage: `draft` (or leave empty).

## Credits

`skills/video-director/` is © 2026 win4r, MIT licence (see its LICENSE). Kokoro-82M is Apache 2.0.
FLUX.1 [schnell] is Apache 2.0 (Black Forest Labs).
